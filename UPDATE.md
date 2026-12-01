# UPDATE: SQLite 저장/이어하기 도입 계획

## 배경
현재는 `Game`이 `_player`, `_inventory`, `_highest_unlocked`, `_cleared`를 메모리에만 들고 있어 종료하면 모두 사라진다. (`confirm_quit()`도 "기록은 저장되지 않습니다"라고 안내한다.)
SQLite(표준 `sqlite3`, 설치 불필요)로 **캐릭터 상태 + 인벤토리 + 스테이지 진행도**를 저장하고 "이어하기"를 지원한다. 전투 도중 상태는 저장하지 않고, 스테이지 사이에만 저장한다.

## 결정 사항
- DB: SQLite (`data/game.db`)
- 저장 범위: 진행 상황 이어하기 (캐릭터, 인벤토리, 열린·클리어한 스테이지). 플레이 기록·랭킹은 이번 범위에서 제외.

## 저장 대상과 현재 코드의 걸림돌

| 데이터 | 현재 위치 | 문제 → 필요한 수정 |
|---|---|---|
| HP | `Unit.__hp` ([core/unit.py](core/unit.py)) | 읽기 전용이고 `take_damage`로만 변경됨 → 복원용 공개 메서드 필요 |
| max_hp, atk | `Player`, `Unit.atk` | 무기 장착이 `atk`를 직접 올리고 장착 사실은 기록되지 않음 → **atk 값 자체를 저장** |
| MP | `Mage.__mp` ([characters/player.py](characters/player.py)) | getter만 있음 → 복원 수단 필요 |
| 인벤토리 | `Inventory.__items` ([items/inventory.py](items/inventory.py)) | `Potion(heal_amount)`, `Weapon(atk_bonus)`의 이름·가격·수치를 직렬화해야 함. `add_item`은 호출마다 "획득했습니다"를 출력함 |
| 진행도 | `Game._highest_unlocked`, `_cleared` | 그대로 저장 |
| 직업 | `CHARACTER_CLASSES` ([game/game.py](game/game.py)) | 클래스 이름 ↔ 클래스 매핑 필요 |

## 수정 사항

### 1. 신규 `db/` 패키지 (저장 계층)
- `db/database.py`: `Database` 클래스. `sqlite3` 연결, 테이블 생성, `save_game(state)`, `load_game(slot)`, `list_saves()`, `delete_save()`.
- 파일은 `data/game.db`. `.gitignore`에 추가한다.
- 테이블:
  - `save_slot(id, character_class, name, hp, max_hp, atk, mp, highest_unlocked, updated_at)`
  - `cleared_stage(slot_id, stage)`
  - `inventory_item(slot_id, position, item_type, name, price, value)` — `item_type`은 `Potion`/`Weapon`, `value`는 `heal_amount`/`atk_bonus`
- `core/exceptions.py`에 `DatabaseError(GameError)`, `SaveNotFoundError` 추가. `sqlite3.Error`는 `Database` 안에서 잡아 `DatabaseError`로 변환해 기존 예외 계층을 유지한다.
- 저장은 트랜잭션 하나로 처리해 중간 실패 시 세이브가 깨지지 않게 한다.

### 2. 도메인 클래스에 상태 내보내기/복원 추가 (캡슐화 유지)
- `core/unit.py`: `restore_hp(value)` 공개 메서드 추가 (0~max 범위 검증). 외부에서 `__hp`를 직접 건드리지 않는다.
- `characters/player.py`: `Player.to_dict()` / `from_dict()`. `Mage`는 `mp`를 포함하도록 오버라이딩한다. `Player.heal()`이 `take_damage(-n)` 편법을 쓰는 부분도 `Unit`의 공개 메서드로 정리한다(선택).
- `items/item.py`: `Item.to_dict()` + `Item.from_dict()`(type → 클래스 매핑 팩토리). `Potion`/`Weapon`이 자기 수치를 추가하도록 오버라이딩한다.
- `items/inventory.py`: `to_list()`, `load_items(list)` 추가. `load_items`는 출력 없이 내부 리스트를 채워 복원 시 "획득했습니다" 메시지가 나오지 않게 한다.

### 3. `game/game.py` 흐름 변경
- 메인 메뉴: `1. 새 게임  2. 이어하기  3. 종료`
- `_new_run()`: 새 슬롯 생성. 기존 세이브가 있으면 덮어쓸지 확인한다.
- 신규 `_load_run()`: `Database.load_game()`으로 플레이어·인벤토리·진행도를 복원한다. 세이브가 없으면 안내 후 메뉴로 복귀한다(`SaveNotFoundError`).
- 저장 시점: 스테이지 클리어 직후(`_on_clear`), 패배 후 HP 회복 직후(`_on_defeat`), 종료 확정 시. 전투 도중 종료하면 마지막 저장 시점으로 돌아간다.
- `_player_max_hp`는 `Player.max_hp`와 중복이므로 제거하고 `_restore_hp`가 `player.max_hp`를 쓰게 한다.
- DB 오류가 나도 게임이 멈추지 않도록 저장 실패는 경고만 출력하고 계속 진행한다.

### 4. UI·문서
- `game/ui.py`의 `confirm_quit()` 문구를 현재 동작에 맞게 수정한다 ("마지막 저장 이후 진행은 사라집니다").
- README에 `db/`, `data/`, 이어하기 규칙, DB 스키마를 추가한다.
- `.gitignore`에 `data/*.db`를 추가한다.

## 변경 파일 요약
- 신규: `db/__init__.py`, `db/database.py`
- 수정: `core/unit.py`, `core/exceptions.py`, `characters/player.py`, `items/item.py`, `items/inventory.py`, `game/game.py`, `game/ui.py`, `README.md`, `.gitignore`

## 팀 협업 시 유의점
`core/`, `items/`, `characters/`는 담당자가 각각 다르고 `core/`는 "수정 시 팀 합의" 원칙이므로, 도메인 클래스 수정은 담당자와 사전 합의가 필요하다. 이 계획은 기존 공개 API(`add_item`, `use_item`, `attack` 등)를 바꾸지 않고 메서드만 추가한다.

## 검증 방법
1. `python main.py` → 새 게임 → 캐릭터 선택 → 스테이지 1 클리어 → 종료.
2. 재실행 → 이어하기 → 직업, HP, ATK(무기 장착 후), 인벤토리 내용, 열린 스테이지가 동일한지 확인.
3. 마법사로 MP를 소모한 뒤 저장/이어하기 → MP 유지 확인.
4. 세이브 없이 이어하기 → 오류 없이 안내 후 메뉴 복귀.
5. `data/game.db`를 삭제하거나 손상시킨 상태로 실행 → `DatabaseError` 처리로 게임이 죽지 않는지 확인.
6. 임시 DB 파일로 `Database` 저장→로드 왕복 테스트 스크립트 실행.

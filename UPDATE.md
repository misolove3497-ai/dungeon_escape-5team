> 상태: **구현 완료.** 아래 계획대로 구현했고, 종료 시 저장은 위 이유로 제외했다.

# UPDATE: SQLite 저장/이어하기 도입 계획

## 배경
현재는 `Game`이 `_player`, `_inventory`, `_highest_unlocked`, `_cleared`를 메모리에만 들고 있어 종료하면 모두 사라진다. (`confirm_quit()`도 "기록은 저장되지 않습니다"라고 안내한다.)
SQLite(표준 `sqlite3`, 설치 불필요)로 **캐릭터 상태 + 인벤토리 + 스테이지 진행도**를 저장하고 "이어하기"를 지원한다. 전투 도중 상태는 저장하지 않고, 스테이지 사이에만 저장한다.

## 결정 사항
- DB: SQLite (`db/game.db`)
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
- 파일은 `db/game.db` (CLAUDE.md 규칙: DB 관련 파일은 db 폴더에 모은다). `.gitignore`에 추가한다.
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
- 저장 시점: 새 게임 캐릭터 선택 직후, 스테이지 클리어 직후(`_on_clear`), 패배 후 HP 회복 직후(`_on_defeat`). 종료 확정 시에는 저장하지 않는다(전투 도중 상태가 저장되는 것을 막기 위해). 전투 도중 종료하면 마지막 저장 시점으로 돌아간다.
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
5. `db/game.db`를 삭제하거나 손상시킨 상태로 실행 → `DatabaseError` 처리로 게임이 죽지 않는지 확인.
6. 임시 DB 파일로 `Database` 저장→로드 왕복 테스트 스크립트 실행.

---

# 추가 변경 (2차): 캐릭터 슬롯 3개 + 공격 간소화

## 요구사항
- 캐릭터 슬롯은 3개. 슬롯을 고르면 **종료 직전 스테이지부터 다시 시작**한다.
- 공격 방식이 번거로우므로 간소화한다.

## 변경 내용
- **슬롯:** 메인 메뉴를 `1. 게임 시작  2. 종료`로 바꾸고, 시작하면 슬롯(1~3) 화면이 나온다. 빈 슬롯은 캐릭터를 골라 스테이지 1부터, 저장된 슬롯은 저장된 스테이지부터 시작한다. `4. 슬롯 삭제`도 지원한다. 기존의 "스테이지 선택" 화면은 흐름에서 제거했다.
- **저장 시점:** 스테이지를 시작할 때마다, 그리고 클리어했을 때 저장한다. 전투 중 종료하면 그 스테이지 시작 시점 상태로 같은 스테이지를 다시 시작한다. 클리어 후 선택 화면에서 종료하면 다음 스테이지부터 이어진다.
- **DB:** `save_slot`에 `current_stage` 열을 추가했다. 이전 버전 DB는 시작할 때 자동으로 열을 추가한다(`ALTER TABLE`). `Database`에는 `list_saves()`와 슬롯 번호 검사(1~3)를 추가했고, 슬롯 번호는 모든 메서드의 필수 인자가 되었다.
- **공격 간소화:** 몬스터가 여러 마리여도 대상을 고르지 않고 맨 앞의 살아 있는 몬스터를 자동으로 공격한다. 내 턴에서 `Enter`만 눌러도 공격한다(`read_choice`에 `default` 인자 추가).

## 영향 받은 파일
`db/database.py`, `game/game.py`, `game/battle.py`, `game/ui.py`, `README.md`

## 참고
- `StageLockedError`는 스테이지 선택 화면과 함께 쓰이지 않게 되었지만, 예외 계층 유지를 위해 남겨 두었다.
- 대상 선택이 사라져서 약한 몬스터를 먼저 잡는 전략은 쓸 수 없다. 필요하면 "대상 선택" 옵션을 다시 추가할 수 있다.

## 버그 수정: 다음 스테이지로 가도 2단계로 되돌아오는 문제
- 원인: 스테이지를 클리어해도 HP가 회복되지 않아, 낮은 HP로 다음 스테이지에 들어가 패배 → 이전 스테이지로 후퇴 → 다시 클리어 → 같은 패배가 반복되었다.
- 수정: `Game._on_clear()`에서 클리어할 때 HP를 전부 회복한다.
- 남은 과제(밸런스): 회복해도 `Enter` 연타만으로는 마법사가 스테이지 2, 궁수가 3, 전사가 4에서 패배한다(물약 미사용 기준). 몬스터 수치나 보상 아이템 조정이 필요하면 별도 결정이 필요하다.

## 추가 변경 (3차): 클리어 보상 물약, HP 표시
- 스테이지를 클리어하면 회복 물약을 1개 보상으로 받는다(`Game._give_clear_reward`). 인벤토리가 가득 차면 안내만 하고 넘어간다.
- 전투 화면에 내 HP를 `현재/최대 [게이지]`로 표시하고(마법사는 MP도 표시), 내 턴 메뉴와 몬스터 공격 결과에도 `현재/최대` HP를 보여 준다.

## 추가 변경 (4차): 스테이지 성장 + 장비(무기·갑옷·투구)
- **성장:** 스테이지를 처음 클리어할 때마다 최대 HP +15, 공격력 +2 (`Player.grow()`, 반복 클리어로는 오르지 않음).
- **장비:** `Equipment`(부모) → `Weapon`(공격력), `Armor`(방어력), `Helmet`(최대 HP). 부위별 1개 착용, 같은 부위는 교체되고 이전 장비는 인벤토리로 돌아온다. 착용은 턴을 소비하지 않는다.
- **방어력:** `Player.take_damage()`를 오버라이딩해 양수 피해를 방어력만큼 줄인다(최소 1). 회복(음수)은 영향 없음.
- **보상:** 스테이지 첫 클리어 시 장비 지급(`items/loot.py`: 1 가죽 투구 / 2 가죽 갑옷 / 3 철검 / 4 철 투구). 인벤토리가 가득 차면 받지 못한다.
- **저장:** `save_slot.defense` 열과 `equipment_item` 테이블 추가. 이전 DB는 시작할 때 자동으로 `defense` 열이 추가된다.
- **기존 동작 변경:** 예전 `Weapon`은 사용하면 공격력이 누적되고 사라졌지만, 이제 착용·교체 방식이다. `Inventory.use_item()`은 장비 교체 시 벗은 장비를 인벤토리에 되돌려 넣는다.
- **밸런스 시뮬레이션:** 성장·장비·물약을 활용하면 세 직업 모두 스테이지 5를 클리어한다. 장비를 착용하지 않고 `Enter`만 누르면 마법사와 궁수는 스테이지 4에서 막히고, 전사는 클리어한다.

## 추가 변경 (5차): 몬스터 드랍 (확률은 DB 저장)
- **드랍:** 몬스터를 쓰러뜨리면 드랍표의 각 줄을 확률로 굴려 물약·장비를 인벤토리에 넣는다. 가득 차면 놓친다 (`Battle._drop_items`).
- **DB:** `drop_rate` 테이블(monster_type, item_type, name, price, value, chance 0~100%)을 추가했다. 테이블이 비어 있을 때만 `DEFAULT_DROPS`(db/database.py)로 채우므로, DB에서 확률을 고치면 그대로 유지된다. 이전 DB도 시작할 때 자동으로 만들어지고 채워진다.
- **구조:** `Database.load_drops()` → `items/loot.py`의 `DropTable.roll(monster)` → `Battle`. `Game`이 시작할 때 드랍표를 한 번 불러와 전투에 넘긴다. DB를 못 열면 기본표를 메모리에서 쓴다.
- 잘못된 행(알 수 없는 아이템 종류 등)은 건너뛴다.
- 기본 확률은 README의 '몬스터 드랍' 표 참고.

## 추가 변경 (6차): origin/monster 브랜치 병합 (몬스터 데이터를 DB에서 읽기)
- `origin/monster`(몬스터 데이터를 SQLite에서 읽기)를 병합했다. 충돌한 `db/database.py`, `db/__init__.py`, `.gitignore`는 다음과 같이 풀었다.
  - `Database`는 하나로 통합: 슬롯 저장·드랍표 기능에 `monster` 쪽의 `load_stage_monsters()`, `reset_monster_data()`, `path`를 옮겨 왔다. 생성자가 몬스터 테이블도 함께 만들고 기본 데이터를 채운다.
  - `DatabaseError`는 `core/exceptions.py`의 것으로 통일했다 (`db`에서 다시 내보냄).
  - `.gitignore`는 `db/*.db`.
- `create_monsters(floor, database=None)`: `Game`이 가진 `Database`를 넘겨 쓰게 했다(없으면 기본 DB 파일을 연다).
- `Game._play_run()`: 몬스터 데이터를 읽지 못해 `MonsterError`가 나면 프로그램이 죽지 않고 오류를 보여 준 뒤 메인 메뉴로 돌아간다.
- 확인: 몬스터 구성·능력치가 병합 전과 동일, 기존 세이브 3건 보존, DB에서 수치 변경 반영, `reset_monster_data()`가 세이브를 지우지 않음, 드랍 동작.

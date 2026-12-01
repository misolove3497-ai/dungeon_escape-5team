# Dungeon Escape

파이썬 콘솔로 즐기는 턴제 던전 탈출 RPG입니다.
캐릭터를 고르고 스테이지를 돌파하며, 전투 중 인벤토리의 아이템·장비를 사용할 수 있습니다.

## 팀 역할

| 담당 | 팀원 | 패키지 |
|---|---|---|
| 캐릭터 | 김재철 | `characters/` |
| 몬스터 | 임유빈 | `monsters/` |
| 아이템·인벤토리 | 김도언(강사님) | `items/` |
| 게임 진행·전투 | 김경훈 | `game/`, `main.py` |

`core/`는 공통 모듈(강사 제공)이며, 수정할 때는 팀원과 합의합니다.

## 실행 방법

```bash
python main.py
```

- Python 3.x 표준 라이브러리만 사용하며 별도 설치가 필요 없습니다.
- 게임 중 `Ctrl+C`를 누르거나, 전투·스테이지 선택 화면에서 종료 메뉴를 고르면 안전하게 종료됩니다.

## 요구사항

1. 캡슐화, 오버라이딩, 상속, 예외처리를 적용하고 함수 주석(docstring)을 충실히 작성한다.
2. 실행은 `main.py`로 한다.
3. 흐름은 캐릭터 목록 → 캐릭터 선택 → 스테이지 선택 순서다.
4. 스테이지를 클리어하면 같은 스테이지를 반복할지, 다음 스테이지로 갈지 고를 수 있다.
5. 스테이지가 올라갈수록 몬스터가 강해진다.
6. 승리하면 다음 스테이지가 열리고, 패배하면 이전 스테이지로 돌아간다.
7. 전투는 턴제이며, 내 턴에 인벤토리를 열어 장비·아이템을 사용할 수 있다.

## 게임 규칙

### 캐릭터

| 직업 | HP | 공격력 | 특징 |
|---|---|---|---|
| 전사 | 150 | 12 | 높은 체력, 파워 스트라이크 |
| 마법사 | 90 | 8 | MP 50, 파이어볼(MP 10 소모, 2배 피해). MP가 부족하면 기본 피해 |
| 궁수 | 110 | 10 | 연속 사격 |

게임을 시작하면 회복 물약 1개가 든 인벤토리를 받습니다.

### 스테이지와 몬스터

총 5개 스테이지이며, 층이 오를 때마다 몬스터 HP는 +25%, 공격력은 +15%씩 늘어납니다(1층 기준 HP 30 / ATK 5).

| 스테이지 | 등장 몬스터 |
|---|---|
| 1 | 슬라임 ×2 |
| 2 | 슬라임 ×3 |
| 3 | 고블린 ×2 |
| 4 | 고블린 ×2, 슬라임 ×1 |
| 5 | 보스 ×1, 고블린 ×1 |

### 진행 흐름

```
메인 메뉴 → 캐릭터 선택 → 스테이지 선택 → 전투
   ├ 승리: 스테이지 클리어 → 같은 스테이지 반복 / 다음 스테이지 선택
   │        (스테이지 5 클리어 시 게임 클리어)
   └ 패배: HP 회복 후 이전 스테이지로 이동
```

### 전투 (턴제)

라운드마다 플레이어 턴 → 몬스터 턴 순으로 진행하며, 몬스터가 모두 쓰러지면 승리, 플레이어의 HP가 0이 되면 패배합니다.

내 턴에는 다음 중 하나를 고릅니다.

1. 공격: 몬스터가 여럿이면 대상을 고릅니다.
2. 인벤토리: 아이템·장비를 사용합니다. 사용에 성공해야 턴이 넘어가며, 취소하거나 실패하면 다시 고릅니다.
3. 게임 종료: 확인 후 종료합니다.

## 프로젝트 구조

```
dungeon_escape-5team/
├── main.py                  # 실행 시작점 (python main.py)
├── README.md
│
├── core/                    # 공통 (수정 시 팀 합의)
│   ├── unit.py              # Unit 부모 클래스 (HP 캡슐화, take_damage)
│   └── exceptions.py        # 사용자 정의 예외 (GameError 계층)
│
├── characters/              # 캐릭터 담당
│   └── player.py            # Player, Warrior, Mage, Archer
│
├── monsters/                # 몬스터 담당
│   └── monster.py           # Monster, Slime, Goblin, Boss, create_monsters(floor)
│
├── items/                   # 아이템·인벤토리 담당
│   ├── item.py              # Item, Potion, Weapon
│   └── inventory.py         # Inventory
│
└── game/                    # 게임 진행·전투 담당
    ├── game.py              # Game (메뉴, 스테이지 선택·이동, 전체 통합)
    ├── battle.py            # Battle, BattleResult (턴제 전투 루프)
    └── ui.py                # 입력 검증(read_choice), 종료 확인(confirm_quit)
```

## 클래스 구조

### 상속

```
Unit
├── Player
│   ├── Warrior
│   ├── Mage
│   └── Archer
└── Monster
    ├── Slime
    ├── Goblin
    └── Boss

Item
├── Potion   # 체력 회복
└── Weapon   # 공격력 증가
```

### 예외

```
Exception
└── GameError
    ├── ItemError
    │   ├── ItemUseError
    │   ├── InventoryFullError
    │   └── ItemNotFoundError
    ├── InvalidChoiceError     # 잘못된 메뉴 입력
    ├── StageLockedError       # 열리지 않은 스테이지 선택
    ├── MonsterError           # monsters/monster.py
    └── GameQuitRequested      # game/ui.py (게임 종료 요청)
```

## 객체지향 적용 포인트

| 개념 | 적용 예 |
|---|---|
| 캡슐화 | `Unit.__hp`(읽기 전용 property, `take_damage()`로만 변경), `Mage.__mp`, `Monster.__floor`, `Inventory` 내부 목록 |
| 상속 | `Unit` → `Player`/`Monster` → 직업·몬스터 종류, `Item` → `Potion`/`Weapon` |
| 오버라이딩 | 직업·몬스터별 `attack()`, 아이템별 `use()` |
| 예외처리 | `GameError` 계층, 입력 검증(`InvalidChoiceError`), 인벤토리·스테이지 오류 처리 |

"""게임 전체 진행을 담당하는 Game 클래스.

흐름:
    메인 메뉴 → 캐릭터 슬롯(1~3) 선택 → 전투
    - 빈 슬롯: 캐릭터를 골라 스테이지 1부터 시작
    - 저장된 슬롯: 종료 직전 스테이지부터 다시 시작
    - 승리: 다음 스테이지 / 같은 스테이지 반복 중 선택
    - 패배: 이전 스테이지로 돌아가고 HP를 회복한 뒤 재도전

외부 모듈 계약 (담당자와 맞춰야 하는 부분):
    characters.player : Warrior, Mage, Archer  (Unit 자식, 인자 없이 생성 가능)
    monsters.monster  : create_monsters(floor) -> list[Monster]
    items.item        : Potion (인자 없이 생성 가능)
    items.inventory   : Inventory()
                        .items                 -> 아이템 목록 복사본 (list)
                        .add_item(item)        -> 아이템 추가
                        .use_item(index, user) -> 성공 True / 실패 False
                                                  (실패 사유는 내부에서 출력)
"""
from characters.player import Archer, Mage, Player, Warrior
from game.battle import Battle, BattleResult
from game.ui import GameQuitRequested, confirm_quit, read_choice
from items.inventory import Inventory
from items.item import Equipment, Item, Potion
from items.loot import DropTable, create_stage_reward
from monsters.monster import MonsterError, create_monsters
from core.exceptions import DatabaseError, GameError, InventoryFullError, SaveNotFoundError
from db.database import DEFAULT_DROPS, MAX_SLOTS, Database

MAX_STAGE = 5  # 마지막 스테이지 번호 (이것을 클리어하면 게임 클리어)
CHARACTER_CLASSES = [
    ("전사 (Warrior)", Warrior),
    ("마법사 (Mage)", Mage),
    ("궁수 (Archer)", Archer),
]


class Game:
    """게임의 메뉴, 캐릭터/스테이지 선택, 층 이동, 전투 호출을 통합 관리한다.

    Attributes:
        player: 현재 플레이어 캐릭터 (캐릭터 선택 후 설정)
        inventory: 플레이어 인벤토리
    """

    def __init__(self, database=None):
        """게임 상태를 초기화한다. 실제 진행은 run()에서 시작한다.

        Args:
            database (Database | None): 저장소. 없으면 기본 DB 파일(db/game.db)을 쓴다.
        """
        self._db = database
        self._drops = None           # 몬스터 드랍표 (run() 시작 때 DB에서 불러온다)
        self._slot = None            # 선택한 저장 슬롯 번호 (저장소가 없으면 None)
        self._current_stage = 1      # 지금 도전 중인(이어할) 스테이지
        self._player = None
        self._inventory = None
        self._highest_unlocked = 1   # 지금까지 열린 가장 높은 스테이지
        self._cleared = set()        # 클리어한 스테이지 번호 집합

    # ------------------------------------------------------------------
    # 공개 메서드
    # ------------------------------------------------------------------
    def run(self):
        """메인 메뉴 루프를 실행한다. 종료를 고르거나 입력이 끝나면 반환한다."""
        print("=" * 40)
        print("         DUNGEON ESCAPE")
        print("=" * 40)
        if not self._open_database():
            print("[경고] 저장 기능을 사용할 수 없습니다. 진행 상황이 저장되지 않습니다.")
        self._load_drops()
        try:
            while True:
                print("\n1. 게임 시작  2. 종료")
                if read_choice("선택: ", 1, 2) == 2:
                    break
                if self._select_slot():
                    self._play_run()
        except GameQuitRequested:
            pass  # 게임 도중 종료를 확정한 경우
        print("게임을 종료합니다.")

    # ------------------------------------------------------------------
    # 게임 진행 흐름
    # ------------------------------------------------------------------
    def _load_drops(self):
        """몬스터 드랍표를 DB에서 불러온다. DB를 쓸 수 없으면 기본 드랍표를 쓴다."""
        rows = None
        if self._db is not None:
            try:
                rows = self._db.load_drops()
            except DatabaseError as e:
                print(f"[저장소 오류] 드랍표를 불러올 수 없어 기본값을 씁니다: {e}")
        if rows is None:
            keys = ("monster_type", "item_type", "name", "price", "value", "chance")
            rows = [dict(zip(keys, row)) for row in DEFAULT_DROPS]
        self._drops = DropTable(rows)

    def _open_database(self):
        """저장소를 준비한다.

        Returns:
            bool: 저장소를 사용할 수 있으면 True, 실패하면 False
        """
        if self._db is None:
            try:
                self._db = Database()
            except DatabaseError as e:
                print(f"[저장소 오류] {e}")
                return False
        return True

    def _select_slot(self):
        """캐릭터 슬롯(1~3) 화면을 보여 주고 시작할 게임을 준비한다.

        - 비어 있는 슬롯: 새 캐릭터를 만들어 스테이지 1부터 시작한다.
        - 저장된 슬롯: 종료 직전의 스테이지부터 다시 시작한다.
        - 4번으로 슬롯을 삭제할 수 있다.
        저장소를 쓸 수 없으면 슬롯 없이 새 캐릭터로 바로 시작한다(저장 안 됨).

        Returns:
            bool: 게임을 시작할 준비가 되었으면 True, 뒤로 갔으면 False
        """
        if self._db is None:
            self._slot = None
            self._new_run()
            return True
        while True:
            saves = self._list_saves()
            print("\n[캐릭터 슬롯]")
            for slot, info in saves.items():
                if info is None:
                    print(f"  {slot}. (빈 슬롯)")
                else:
                    print(f"  {slot}. {info['name']} - 스테이지 {info['current_stage']}, "
                          f"HP {info['hp']}/{info['max_hp']}")
            print("  4. 슬롯 삭제  0. 뒤로")
            choice = read_choice("선택: ", 0, 4)
            if choice == 0:
                return False
            if choice == 4:
                self._delete_slot(saves)
                continue
            self._slot = choice
            if saves[choice] is None:
                self._new_run()
                return True
            if self._load_run(choice):
                return True

    def _list_saves(self):
        """슬롯별 저장 요약을 가져온다. 저장소 오류가 나면 모두 빈 슬롯으로 본다.

        Returns:
            dict[int, dict | None]: 슬롯 번호 → 저장 요약(없으면 None)
        """
        try:
            return self._db.list_saves()
        except DatabaseError as e:
            print(f"[저장소 오류] {e}")
            return {slot: None for slot in range(1, MAX_SLOTS + 1)}

    def _delete_slot(self, saves):
        """삭제할 슬롯을 고르게 하고, 확인을 받은 뒤 지운다.

        Args:
            saves (dict): _list_saves() 결과 (저장이 있는 슬롯만 삭제 가능)
        """
        slot = read_choice("삭제할 슬롯 번호 (0. 취소): ", 0, MAX_SLOTS)
        if slot == 0:
            return
        if saves[slot] is None:
            print("비어 있는 슬롯입니다.")
            return
        print(f"슬롯 {slot}의 '{saves[slot]['name']}' 저장 데이터를 삭제할까요?")
        print("  1. 예  2. 아니오")
        if read_choice("선택: ", 1, 2) == 1:
            try:
                self._db.delete_save(slot)
                print("삭제했습니다.")
            except DatabaseError as e:
                print(f"[저장소 오류] {e}")

    def _new_run(self):
        """새 캐릭터를 만들고 스테이지 1부터 시작하도록 상태를 초기화한다."""
        self._select_character()
        self._highest_unlocked = 1
        self._cleared = set()
        self._current_stage = 1

    def _save(self):
        """현재 진행 상황(이어할 스테이지 포함)을 선택한 슬롯에 저장한다.

        저장소나 슬롯이 없으면 아무것도 하지 않고, 저장에 실패해도 게임은 계속 진행한다.
        """
        if self._db is None or self._slot is None:
            return
        state = {
            "player": self._player.to_dict(),
            "inventory": self._inventory.to_list(),
            "equipment": {part: item.to_dict()
                          for part, item in self._player.equipment.items()},
            "highest_unlocked": self._highest_unlocked,
            "current_stage": self._current_stage,
            "cleared": self._cleared,
        }
        try:
            self._db.save_game(state, self._slot)
        except DatabaseError as e:
            print(f"[경고] 저장에 실패했습니다: {e}")

    def _load_run(self, slot):
        """슬롯의 저장 데이터를 불러와 플레이어·인벤토리·진행도를 복원한다.

        Args:
            slot (int): 불러올 슬롯 번호

        Returns:
            bool: 불러오기에 성공했으면 True, 저장이 없거나 손상되었으면 False
        """
        try:
            data = self._db.load_game(slot)
            player = Player.from_dict(data["player"])
            inventory = Inventory()
            inventory.load_items([Item.from_dict(d) for d in data["inventory"]])
            for part, item_data in data["equipment"].items():
                item = Item.from_dict(item_data)
                if not isinstance(item, Equipment) or item.SLOT != part:
                    raise ValueError(f"착용 장비 데이터가 올바르지 않습니다: {part}")
                player.attach_equipment(item)
            highest = data["highest_unlocked"]
            current = data["current_stage"]
            if not (1 <= current <= highest <= MAX_STAGE):
                raise ValueError(f"스테이지 값이 올바르지 않습니다: {current}/{highest}")
        except SaveNotFoundError:
            print("저장된 게임이 없습니다.")
            return False
        except (GameError, ValueError, KeyError, TypeError) as e:
            print(f"[오류] 저장 데이터를 불러올 수 없습니다: {e}")
            return False
        self._player = player
        self._inventory = inventory
        self._highest_unlocked = highest
        self._current_stage = current
        self._cleared = set(data["cleared"])
        print(f"\n{player.name}(HP {player.hp}/{player.max_hp}) 불러왔습니다. "
              f"스테이지 {current}부터 다시 시작합니다.")
        return True

    def _play_run(self):
        """전투 → 클리어/패배 처리를 반복하다가 게임이 끝나면 반환한다.

        스테이지를 시작할 때마다 저장하므로, 중간에 종료해도 그 스테이지부터 다시 시작한다.
        - 승리: 다음 스테이지 또는 같은 스테이지 반복을 고른다.
        - 패배: 이전 스테이지로 자동 이동하고 HP를 회복한 뒤 바로 재도전한다.
        """
        stage = self._current_stage
        while True:
            self._current_stage = stage
            self._save()
            try:
                result = self._fight(stage)
            except MonsterError as e:
                # 몬스터 데이터(DB)를 읽지 못하면 전투를 할 수 없으므로 메뉴로 돌아간다.
                print(f"[오류] 몬스터를 불러올 수 없어 게임을 중단합니다: {e}")
                return

            if result == BattleResult.LOSE:
                stage = self._on_defeat(stage)
                continue

            self._on_clear(stage)
            if stage == MAX_STAGE:
                print("\n*** 모든 스테이지를 클리어했습니다! 게임 클리어! ***")
                return
            stage = self._choose_next_stage(stage)

    def _select_character(self):
        """캐릭터 목록에서 캐릭터를 고르고 플레이어와 인벤토리를 만든다.

        캐릭터 생성 시 최대 HP를 기록해 두어 패배 후 회복에 사용한다.
        """
        print("\n[캐릭터 선택]")
        for i, (label, _) in enumerate(CHARACTER_CLASSES, start=1):
            print(f"  {i}. {label}")
        index = read_choice("선택: ", 1, len(CHARACTER_CLASSES)) - 1

        _, player_class = CHARACTER_CLASSES[index]
        self._player = player_class()

        # 시작 아이템: 포션 1개 (아이템 담당 구현에 맞춰 조정)
        self._inventory = Inventory()
        self._inventory.add_item(Potion())
        print(f"\n{self._player.name}을(를) 선택했습니다.")

    def _fight(self, stage):
        """해당 스테이지의 몬스터를 만들어 전투를 진행한다.

        몬스터 강도는 create_monsters(stage) 안에서 스테이지에 따라 정해진다.

        Args:
            stage (int): 스테이지 번호

        Returns:
            BattleResult: 전투 결과
        """
        monsters = create_monsters(stage, self._db)
        battle = Battle(self._player, monsters, self._inventory, stage, self._drops)
        return battle.start()

    def _on_clear(self, stage):
        """스테이지 클리어 처리: 클리어 기록과 다음 스테이지 개방.

        Args:
            stage (int): 방금 클리어한 스테이지 번호
        """
        first_clear = stage not in self._cleared
        self._cleared.add(stage)
        self._highest_unlocked = max(self._highest_unlocked,
                                     min(stage + 1, MAX_STAGE))
        print(f"\n스테이지 {stage} 클리어!")
        if first_clear:
            self._grow_player()
        # 다음 스테이지를 낮은 HP로 시작해 패배·후퇴가 반복되지 않도록 HP를 회복한다.
        self._restore_hp()
        print(f"HP가 모두 회복되었습니다. (HP {self._player.hp}/{self._player.max_hp})")
        if first_clear:
            self._give_stage_equipment(stage)
        self._give_clear_reward()
        # 선택 화면에서 종료해도 클리어 기록이 남고, 다음 스테이지부터 이어진다.
        self._current_stage = min(stage + 1, MAX_STAGE)
        self._save()

    def _grow_player(self):
        """스테이지를 처음 클리어한 보상으로 캐릭터 능력치를 소폭 올린다."""
        hp_up, atk_up = self._player.grow()
        print(f"성장! 최대 HP +{hp_up}, 공격력 +{atk_up} "
              f"(최대 HP {self._player.max_hp}, 공격력 {self._player.atk})")

    def _give_stage_equipment(self, stage):
        """스테이지 첫 클리어 보상 장비를 인벤토리에 넣는다 (보상이 없거나 가득 차면 건너뜀).

        Args:
            stage (int): 방금 클리어한 스테이지 번호
        """
        item = create_stage_reward(stage)
        if item is None:
            return
        try:
            self._inventory.add_item(item)
            print("   (인벤토리에서 착용하면 능력치가 오릅니다.)")
        except InventoryFullError:
            print(f"인벤토리가 가득 차서 보상 장비({item.name})를 받지 못했습니다.")

    def _give_clear_reward(self):
        """스테이지 클리어 보상으로 회복 물약을 하나 인벤토리에 넣는다.

        인벤토리가 가득 차 있으면 보상을 받지 못하고 안내만 출력한다.
        """
        try:
            self._inventory.add_item(Potion())
        except InventoryFullError:
            print("인벤토리가 가득 차서 보상 물약을 받지 못했습니다.")

    def _choose_next_stage(self, stage):
        """클리어 후 다음 스테이지로 갈지 같은 스테이지를 반복할지 고르게 한다.

        Args:
            stage (int): 방금 클리어한 스테이지 번호

        Returns:
            int: 다음 전투를 진행할 스테이지 번호
        """
        print("\n어떻게 진행할까요?")
        print(f"  1. 다음 스테이지로 (스테이지 {stage + 1})")
        print(f"  2. 같은 스테이지 반복 (스테이지 {stage})")
        print("  3. 게임 종료")
        while True:
            choice = read_choice("선택: ", 1, 3)
            if choice == 1:
                return stage + 1
            if choice == 2:
                return stage
            confirm_quit()  # '아니오'면 같은 선택 화면을 다시 보여 준다.

    def _on_defeat(self, stage):
        """패배 처리: HP를 전부 회복하고 이전 스테이지 번호를 돌려준다.

        Args:
            stage (int): 패배한 스테이지 번호

        Returns:
            int: 다음에 도전할 스테이지 번호 (이전 스테이지, 최소 1)
        """
        previous = max(1, stage - 1)
        print(f"\n패배했습니다. 이전 스테이지({previous})로 돌아갑니다.")
        self._restore_hp()
        return previous

    def _restore_hp(self):
        """플레이어 HP를 최대치로 되돌린다.

        Player.restore_hp()로 최대 체력(max_hp)까지 채운다.
        """
        self._player.restore_hp(self._player.max_hp)

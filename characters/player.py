from core.unit import Unit

class Player(Unit):
    GROW_HP = 15   # 스테이지를 처음 클리어할 때마다 늘어나는 최대 HP
    GROW_ATK = 2   # 스테이지를 처음 클리어할 때마다 늘어나는 공격력

    def __init__(self, name, hp, atk):
        super().__init__(name, hp, atk)
        self.max_hp = hp
        self.defense = 0                 # 방어력: 받는 피해를 이만큼 줄인다 (최소 1)
        self.__equipment = {}            # 비공개: 부위(weapon/armor/helmet) -> 착용 중인 장비

    @property
    def equipment(self):
        """착용 중인 장비의 복사본 {부위: 장비}를 반환한다 (읽기 전용)."""
        return dict(self.__equipment)

    def take_damage(self, amount):
        """피해를 받는다. 양수 피해는 방어력만큼 줄어들고(최소 1), 음수(회복)는 그대로 처리한다.

        Args:
            amount (int): 받는 피해량 (음수면 HP 회복)
        """
        if amount > 0:
            amount = max(1, amount - self.defense)
        super().take_damage(amount)

    def grow(self):
        """스테이지 클리어 성장: 최대 HP와 공격력이 소폭 오른다 (현재 HP는 그대로).

        Returns:
            tuple[int, int]: (늘어난 최대 HP, 늘어난 공격력)
        """
        self.max_hp += self.GROW_HP
        self.atk += self.GROW_ATK
        return self.GROW_HP, self.GROW_ATK

    def equip(self, item):
        """장비를 착용한다. 같은 부위에 착용 중인 장비가 있으면 벗기고 반환한다.

        Args:
            item (Equipment): 착용할 장비 (SLOT, apply_to, remove_from 을 가진 객체)

        Returns:
            Equipment | None: 교체되어 벗겨진 이전 장비 (없으면 None)
        """
        previous = self.__equipment.get(item.SLOT)
        if previous is not None:
            previous.remove_from(self)
        item.apply_to(self)
        self.__equipment[item.SLOT] = item
        return previous

    def attach_equipment(self, item):
        """저장에서 복원할 때 쓴다: 능력치는 이미 저장 값에 반영되어 있으므로 올리지 않고 기록만 한다.

        Args:
            item (Equipment): 착용 중이던 장비
        """
        self.__equipment[item.SLOT] = item

    def heal(self, amount):
        """HP를 amount만큼 회복한다 (max_hp를 넘지 않음). 실제 회복량을 반환한다.

        Unit의 __hp는 직접 바꿀 수 없으므로 take_damage(음수)로 HP를 올린다.
        """
        if amount <= 0 or not self.is_alive():
            return 0
        healed = min(amount, self.max_hp - self.hp)
        self.take_damage(-healed)
        return healed

    def restore_hp(self, value):
        """체력을 직접 설정한다. 최대 체력(max_hp)을 넘을 수 없다 (오버라이딩).

        Raises:
            ValueError: 값이 올바르지 않거나 max_hp를 넘는 경우
        """
        if isinstance(value, int) and value > self.max_hp:
            raise ValueError(f"체력은 최대 체력({self.max_hp})을 넘을 수 없습니다.")
        super().restore_hp(value)

    def to_dict(self):
        """저장용 딕셔너리로 변환한다. 직업은 클래스 이름으로 기록한다.

        Returns:
            dict: character_class, name, hp, max_hp, atk, defense (+ 직업별 추가 값)
        """
        return {
            "character_class": type(self).__name__,
            "name": self.name,
            "hp": self.hp,
            "max_hp": self.max_hp,
            "atk": self.atk,
            "defense": self.defense,
        }

    @staticmethod
    def from_dict(data):
        """to_dict()로 만든 딕셔너리에서 캐릭터를 복원한다.

        Args:
            data (dict): to_dict() 결과

        Returns:
            Player: 복원된 캐릭터 (Warrior/Mage/Archer 중 하나)

        Raises:
            ValueError: 알 수 없는 직업이거나 값이 올바르지 않은 경우
            KeyError: 필요한 항목이 없는 경우
        """
        classes = {cls.__name__: cls for cls in Player.__subclasses__()}
        cls = classes.get(data["character_class"])
        if cls is None:
            raise ValueError(f"알 수 없는 직업입니다: {data['character_class']}")
        player = cls(data["name"])
        player.max_hp = data["max_hp"]
        player.atk = data["atk"]
        player.defense = data.get("defense", 0)
        player.restore_hp(data["hp"])
        player._apply_extra(data)
        return player

    def _apply_extra(self, data):
        """직업별 추가 저장 값을 복원한다. 필요한 자식 클래스가 오버라이딩한다."""
        pass


class Warrior(Player):
    def __init__(self, name="전사"):
        super().__init__(name, 150, 12)

    def attack(self, target):
        print(f"{self.name}: 파워 스트라이크! ⚔️")
        target.take_damage(self.atk)


class Mage(Player):
    def __init__(self, name="마법사"):
        super().__init__(name, 90, 8)
        self.__mp = 50

    @property
    def mp(self):
        return self.__mp

    def to_dict(self):
        """부모의 저장 항목에 MP를 더해 반환한다 (오버라이딩)."""
        data = super().to_dict()
        data["mp"] = self.__mp
        return data

    def _apply_extra(self, data):
        """저장된 MP를 복원한다 (오버라이딩).

        Raises:
            ValueError: MP가 0 이상의 정수가 아닌 경우
        """
        mp = data.get("mp", self.__mp)
        if isinstance(mp, bool) or not isinstance(mp, int) or mp < 0:
            raise ValueError(f"MP는 0 이상의 정수여야 합니다. (입력값: {mp})")
        self.__mp = mp

    def attack(self, target):
        if self.__mp >= 10:
            self.__mp -= 10
            print(f"{self.name}: 파이어볼!🔥 (MP {self.__mp})")
            target.take_damage(self.atk * 2)
        else:
            print(f"{self.name}: 마나 부족... 지팡이로 툭")
            target.take_damage(self.atk)


class Archer(Player):
    def __init__(self, name="궁수"):
        super().__init__(name, 110, 10)

    def attack(self, target):
        print(f"{self.name}: 연속 사격! 🏹")
        target.take_damage(self.atk)


if __name__ == "__main__":
    dummy = Warrior("허수아비")
    for p in (Warrior(), Mage(), Archer()):
        p.attack(dummy)
        print(f"  → {dummy.name} 체력 {dummy.hp}")

    w = Warrior()
    print(w.max_hp)        # 150
    m = Mage()
    print(m.max_hp)        # 90
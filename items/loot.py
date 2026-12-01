"""스테이지 클리어 보상 장비 표.

처음으로 스테이지를 클리어하면 해당 스테이지의 장비를 한 개 받는다.
(마지막 스테이지는 클리어하면 게임이 끝나므로 보상 장비가 없다.)
"""
import random

from items.item import Armor, Helmet, Item, ItemError, Weapon

# 스테이지 번호 -> 보상 장비를 만들어 주는 함수
_STAGE_REWARDS = {
    1: lambda: Helmet("가죽 투구", 40, 20),
    2: lambda: Armor("가죽 갑옷", 60, 2),
    3: lambda: Weapon("철검", 80, 6),
    4: lambda: Helmet("철 투구", 90, 35),
}


def create_stage_reward(stage):
    """스테이지 첫 클리어 보상 장비를 새로 만들어 돌려준다.

    Args:
        stage (int): 방금 클리어한 스테이지 번호

    Returns:
        Equipment | None: 보상 장비 (보상이 없는 스테이지면 None)
    """
    maker = _STAGE_REWARDS.get(stage)
    return maker() if maker else None


class DropTable:
    """몬스터를 쓰러뜨렸을 때 아이템이 나올지 확률로 정하는 드랍표.

    표의 각 행은 dict(monster_type, item_type, name, price, value, chance)이며
    chance 는 0~100(%)이다. monster_type 이 "*" 이면 모든 몬스터에게 적용된다.
    """

    def __init__(self, rows, rng=None):
        """드랍표를 만든다.

        Args:
            rows (list[dict]): 드랍 행 목록 (Database.load_drops() 결과)
            rng: random.random() 을 가진 객체 (테스트에서 고정값을 쓰려고 바꿀 수 있다)
        """
        self.__rows = list(rows)
        self.__rng = rng or random

    def roll(self, monster):
        """쓰러진 몬스터에 대해 행마다 확률을 굴려 드랍된 아이템 목록을 만든다.

        잘못된 행(알 수 없는 종류, 값 오류 등)은 건너뛴다.

        Args:
            monster: 쓰러진 몬스터 (클래스 이름으로 종류를 구분한다)

        Returns:
            list[Item]: 드랍된 아이템 (없으면 빈 목록)
        """
        kind = type(monster).__name__
        dropped = []
        for row in self.__rows:
            if row["monster_type"] not in (kind, "*"):
                continue
            if self.__rng.random() * 100 >= row["chance"]:
                continue
            try:
                dropped.append(Item.from_dict(row))
            except (ItemError, KeyError, ValueError, TypeError):
                continue
        return dropped

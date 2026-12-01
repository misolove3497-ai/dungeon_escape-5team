"""콘솔 입력 공통 헬퍼.

game 패키지의 여러 화면(메뉴, 전투, 스테이지 선택)에서 공통으로 쓰는
숫자 입력 처리를 모아 둔다.
"""
from core.exceptions import GameError, InvalidChoiceError


class GameQuitRequested(GameError):
    """플레이어가 게임 진행 중 종료를 확정했을 때 발생한다.

    Game.run()에서 잡아 게임을 끝낸다.
    """
    pass


def confirm_quit():
    """게임 종료 여부를 한 번 더 묻는다.

    '예'를 고르면 GameQuitRequested를 발생시켜 게임 전체를 끝내고,
    '아니오'를 고르면 아무 일 없이 반환한다(호출한 화면으로 돌아감).

    Raises:
        GameQuitRequested: 플레이어가 종료에 동의한 경우
    """
    print("\n정말 게임을 종료하시겠습니까? 다음에 이 슬롯으로 시작하면 현재 스테이지를 처음부터 다시 시작합니다.")
    print("  1. 예  2. 아니오")
    if read_choice("선택: ", 1, 2) == 1:
        raise GameQuitRequested()


def parse_choice(raw, low, high, default=None):
    """문자열을 정수로 바꾸고 허용 범위인지 검사한다.

    Args:
        raw (str): 사용자가 입력한 문자열
        low (int): 허용 최솟값 (포함)
        high (int): 허용 최댓값 (포함)
        default (int | None): 빈 입력(Enter만 누름)일 때 쓸 기본 선택. None이면 빈 입력은 오류

    Returns:
        int: 검증을 통과한 선택 번호

    Raises:
        InvalidChoiceError: 정수가 아니거나 범위를 벗어난 경우
    """
    if default is not None and not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        raise InvalidChoiceError("숫자를 입력해 주세요.")
    if not low <= value <= high:
        raise InvalidChoiceError(f"{low}~{high} 사이의 번호를 입력해 주세요.")
    return value


def read_choice(prompt, low, high, default=None):
    """사용자에게 번호를 입력받는다. 잘못된 입력이면 다시 물어본다.

    Args:
        prompt (str): 입력 프롬프트 문자열
        low (int): 허용 최솟값 (포함)
        high (int): 허용 최댓값 (포함)
        default (int | None): Enter만 눌렀을 때 선택될 번호 (None이면 반드시 입력해야 함)

    Returns:
        int: 유효한 선택 번호

    Raises:
        EOFError: 입력 스트림이 끝난 경우 (호출한 쪽에서 종료 처리)
    """
    while True:
        try:
            return parse_choice(input(prompt), low, high, default)
        except InvalidChoiceError as e:
            print(f"[입력 오류] {e}")

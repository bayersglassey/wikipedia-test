from typing import NamedTuple


VOWELS = 'aiueo'


def guess_past(base: str) -> str:
    last_letter = base[-1]
    if last_letter in VOWELS:
        return base + 'd'
    elif last_letter in 'tbd':
        return base + last_letter + 'ed'
    else:
        return base + 'ed'


def guess_gerund(base: str) -> str:
    if len(base) >= 2 and base[-1] in VOWELS and base[-2] not in VOWELS:
        # E.g. 'take' -> 'taking'
        base = base[:-1]
    elif base[-1] in 'tbd':
        base += base[-1]
    return base + 'ing'


class EnglishVerb(NamedTuple):
    base: str
    present: str = None
    past: str = None
    past_participle: str = None
    gerund: str = None

    def __post_init__(self):
        base = self.base
        if self.present is None:
            if base.endswith('s') or base.endswith('ch'):
                self.present = base + 's'
            else:
                self.present = base + 's'
        if self.past is None:
            self.past = guess_past(base)
        if self.past_participle is None:
            self.past_participle = self.past
        if self.gerund is None:
            self.gerund = guess_gerund(base)


ENGLISH_VERBS = (
    EnglishVerb('be', 'is', 'was', 'been'),
    EnglishVerb('go', 'goes', 'went', 'gone'),
    EnglishVerb('do', 'does', 'did', 'done'),
    EnglishVerb('eat', None, 'ate', 'eaten'),
    EnglishVerb('drink', None, 'drank', 'drunk'),
    EnglishVerb('put', None, 'put'),
    EnglishVerb('cut', None, 'cut'),
    EnglishVerb('chew'),
    EnglishVerb('swallow'),
    EnglishVerb('reach'),
    EnglishVerb('pour'),
    EnglishVerb('place'),
    EnglishVerb('take', None, 'took', 'taken'),
    EnglishVerb('give', None, 'gave', 'given'),
    EnglishVerb('sit', None, 'sat'),
    EnglishVerb('stand', None, 'stood'),
    EnglishVerb('grab'),
    EnglishVerb('leave', None, 'left'),
    EnglishVerb('enter'),
    EnglishVerb('walk'),
    EnglishVerb('rustle'),
)

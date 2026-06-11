from random import choice
from typing import List, Iterable
from dataclasses import dataclass
from functools import cached_property
import logging


VOWELS = 'aiueo'


@dataclass
class GenerateOptions:
    verbose: bool = False
    stack: List['Node'] = None

    def __post_init__(self):
        if self.stack is None:
            self.stack = []

    @property
    def depth(self) -> int:
        return len(self.stack)


class Node:
    def __init__(self, name: str):
        self.name = name or f'<UNLABELED: {self.__class__.__name__}>'

    @staticmethod
    def coerce(value) -> 'Node':
        if isinstance(value, Node):
            return value
        elif isinstance(value, str):
            return LiteralNode(value)
        else:
            return TypeError(type(value))

    def generate(self, options: GenerateOptions = None, **kwargs) -> Iterable[str]:
        if options is None:
            options = GenerateOptions(**kwargs)
        if options.verbose:
            print('  ' * options.depth + f"Generating: {self.name}")
        options.stack.append(self)
        try:
            yield from self._generate(options)
        except Exception as ex:
            logging.exception(f"Error while generating {self.name}")
        finally:
            popped = options.stack.pop()
            assert popped is self

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        raise NotImplementedError


class MultiNode(Node):
    def __init__(self, name: str, children: Iterable[Node] = ()):
        super().__init__(name)
        self.children = tuple(Node.coerce(child) for child in children)

    def extend(self, *children):
        self.children += tuple(Node.coerce(child) for child in children)


class LiteralNode(Node):
    def __init__(self, value: str):
        super().__init__(f'<LITERAL: {value!r}>')
        self.value = value

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        if options.verbose:
            print('  ' * options.depth + f"Word: {self.value!r}")
        yield self.value


class PassThroughNode(Node):
    def __init__(self, name: str, child: Node):
        super().__init__(name)
        self.child = Node.coerce(child)

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        yield from self.child.generate(options)


class WeightedNode(PassThroughNode):
    def __init__(self, child: Node, weight: int):
        super().__init__(f'<WEIGHT: {weight}>', child)
        self.weight = weight


class MaxRecursionNode(PassThroughNode):
    def __init__(self, check_node: Node, max_recursion: int = 1, child: Node = None):
        super().__init__(f'<MAX_RECURSION: {max_recursion}>', child or check_node)
        self.check_node = check_node
        self.max_recursion = max_recursion

    def check_recursion(self, options: GenerateOptions) -> bool:
        recursion = sum(1 for node in options.stack if node is self.check_node)
        if options.verbose:
            print('  ' * options.depth + f"Recursion level for {self.check_node.name}: {recursion} (max: {self.max_recursion})")
        ok = recursion < self.max_recursion
        if not ok and options.verbose:
            print('  ' * options.depth + f"...so, skipping {self.child.name}")
        return ok


class OneOfNode(MultiNode):
    def get_choices(self, options: GenerateOptions) -> Iterable[Node]:
        choices = []
        for child in self.children:
            if isinstance(child, WeightedNode):
                for i in range(child.weight):
                    choices.append(child.child)
            elif isinstance(child, MaxRecursionNode):
                if child.check_recursion(options):
                    choices.append(child.child)
            else:
                choices.append(child)
        return choices

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        child = choice(self.get_choices(options))
        if isinstance(child, str):
            yield child
        else:
            yield from child.generate(options)


class SeriesNode(MultiNode):
    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        for child in self.children:
            yield from child.generate(options)


SUBJ = OneOfNode('SUBJ')
VERB = OneOfNode('VERB')
OBJ = OneOfNode('OBJ')

SENTENCE = OneOfNode('SENTENCE')

SUBJ_PRONOUN = OneOfNode('SUBJ_PRONOUN', (
    'I',
    'you',
    'he',
    'she',
    'it',
    'they',
    'we',
    'that',
    'those',
    'these',
))

OBJ_PRONOUN = OneOfNode('OBJ_PRONOUN', (
    'me',
    'you',
    'him',
    'her',
    'it',
    'them',
    'us',
    'that',
    'those',
    'these',
))

NOUN = OneOfNode('NOUN', (
    'apple',
    'orange',
    'banana',
    'fruit',
    'bread',
    'milk',
    'sauce',
    'plate',
    'bowl',
    'cup',
    'liquid',
    'water',
    'juice',
    'pineapple',
    'fork',
    'knife',
    'spoon',
    'cereal',
    'grain',
    'oats',
    'oatmeal',
    'breakfast',
    'lunch',
    'dinner',
    'person',
    'diner',
    'kitchen',
    'table',
    'chair',
    'room',
    'sink',
    'utensil',
    'food',
    'drink',
))

QUALIFIER = OneOfNode('QUALIFIER', (
    'the',
    'a',
    'no',
    'some',
    'all',
))

QUALIFIED_NOUN = SeriesNode('QUALIFIED_NOUN', (QUALIFIER, NOUN))

QUOTED_SENTENCE = SeriesNode('QUOTED_SENTENCE', ('<<', SENTENCE, '>>'))

COMPLEX_NOUN = OneOfNode('COMPLEX_NOUN')
COMPLEX_NOUN.extend(
    WeightedNode(NOUN, 3),
    WeightedNode(QUALIFIED_NOUN, 3),
    MaxRecursionNode(QUOTED_SENTENCE),
)

SUBJ.extend(
    SUBJ_PRONOUN,
    COMPLEX_NOUN,
)

OBJ.extend(
    OBJ_PRONOUN,
    COMPLEX_NOUN,
)

VERB_WORDS = (
    'eat',
    'drink',
    'put',
    'cut',
    'chew',
    'swallow',
    'reach',
    'pour',
    'place',
    'take',
    'give',
    'sit',
    'stand',
    'grab',
)

VERB.extend(*VERB_WORDS)

def past_tense(verb: str) -> str:
    last_letter = verb[-1]
    if last_letter in VOWELS:
        return verb + 'd'
    elif last_letter in 'tbd':
        return verb + last_letter + 'ed'
    else:
        return verb + 'ed'

def ongoing_tense(verb: str) -> str:
    if len(verb) >= 2 and verb[-1] in VOWELS and verb[-2] not in VOWELS:
        # E.g. 'take' -> 'taking'
        verb = verb[:-1]
    elif verb[-1] in 'tbd':
        verb += verb[-1]
    return verb + 'ing'

PAST_VERB = OneOfNode('PAST_VERB', map(past_tense, VERB_WORDS))
ONGOING_VERB = OneOfNode('ONGOING_VERB', map(ongoing_tense, VERB_WORDS))

COMPLEX_VERB = OneOfNode('COMPLEX_VERB', (
    VERB,
    PAST_VERB,
    SeriesNode(None, ('will', VERB)),
    SeriesNode(None, ('was', ONGOING_VERB)),
    SeriesNode(None, ('had', PAST_VERB)),
))
SVO = SeriesNode('SVO', (
    SUBJ,
    COMPLEX_VERB,
    OBJ,
))
SV = SeriesNode('SV', (
    SUBJ,
    COMPLEX_VERB,
))

CONNECTOR_PUNCT = OneOfNode('CONNECTOR_PUNCT', (
    ',',
    ';',
    ':',
    '—',
))

CONNECTOR_WORD = OneOfNode('CONNECTOR_WORD', (
    'and',
    'but',
    'since',
    'however',
    'because',
    'therefore',
))

CONNECTOR = OneOfNode('CONNECTOR', (
    CONNECTOR_WORD,
    CONNECTOR_PUNCT,
    SeriesNode(None, (CONNECTOR_PUNCT, CONNECTOR_WORD)),
))

CONNECTED_SENTENCE = SeriesNode('CONNECTED_SENTENCE', (
    SENTENCE, CONNECTOR, SENTENCE))

PARENTHESIZED_SENTENCE = SeriesNode('PARENTHESIZED_SENTENCE',
    (SENTENCE, '(', SENTENCE, ')'))

SENTENCE.extend(
    WeightedNode(SVO, 2),
    WeightedNode(SV, 2),
    MaxRecursionNode(SENTENCE, 3, CONNECTED_SENTENCE),
    MaxRecursionNode(PARENTHESIZED_SENTENCE, 1),
)


def sentence_str(words: Iterable[str]) -> str:
    if not words:
        return ''
    s = ' '.join(words)

    # Capitalize first letter
    # (we may need to hunt for it past parentheses, quotation marks, etc)
    for i, c in enumerate(s):
        if c.isalnum():
            s = s[:i] + s[i].upper() + s[i+1:]
            break

    s = s.replace('( ', '(')
    s = s.replace(' )', ')')
    s = s.replace(' ,', ',')
    s = s.replace(' ;', ';')
    s = s.replace(' :', ':')
    s = s.replace('<< ', '"')
    s = s.replace(' >>', '"')
    return s + '.'

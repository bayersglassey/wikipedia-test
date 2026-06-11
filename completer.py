from random import choice
from typing import Iterable
from dataclasses import dataclass
from functools import cached_property
import logging


VOWELS = 'aiueo'


@dataclass
class GenerateOptions:
    verbose: bool = False
    depth: int = 0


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
        options.depth += 1
        try:
            yield from self._generate(options)
        except Exception as ex:
            logging.exception(f"Error while generating {self.name}")
        finally:
            options.depth -= 1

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


class WeightedNode(Node):
    def __init__(self, child: Node, weight: int):
        super().__init__(f'<WEIGHT: {weight}>')
        self.child = Node.coerce(child)
        self.weight = weight

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        yield from self.child.generate(options)


class OneOfNode(MultiNode):
    @cached_property
    def choices(self) -> Iterable[Node]:
        choices = []
        for child in self.children:
            if isinstance(child, WeightedNode):
                for i in range(child.weight):
                    choices.append(child)
            else:
                choices.append(child)
        return tuple(choices)

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        child = choice(self.choices)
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
    QUOTED_SENTENCE,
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

SENTENCE.extend(
    WeightedNode(SVO, 2),
    WeightedNode(SV, 2),
    SeriesNode(None, (SENTENCE, CONNECTOR, SENTENCE)),
    SeriesNode(None, (SENTENCE, CONNECTOR, SENTENCE)),
    SeriesNode(None, (SENTENCE, '(', SENTENCE, ')')),
)


def sentence_str(words: Iterable[str]) -> str:
    if not words:
        return ''
    s = ' '.join(words)
    s = s[0].upper() + s[1:] + '.'
    s = s.replace('( ', '(')
    s = s.replace(' )', ')')
    s = s.replace(' ,', ',')
    s = s.replace(' ;', ';')
    s = s.replace(' :', ':')
    s = s.replace('<< ', '"')
    s = s.replace(' >>', '"')
    return s

from random import choice
from typing import List, Dict, Set, Tuple, Iterable, Sequence, Optional
from dataclasses import dataclass

"""

    TODO: figure out the following:

        # This was generated with COMMAND_OR_SENTENCE.generate()
        words = 'sauce had sitted because fruit taked ( they had reached her and he pour us )'.split()

        # ...so why doesn't this find any matches??
        COMMAND_OR_SENTENCE.fullmatch(words, verbose=True)

        # I assume this is indicating that MaxRecursionNode's logic is
        # slightly different when matching vs when generating...

"""


@dataclass
class GenerateOptions:
    verbose: bool = False
    stack: List['Node'] = None
    max_depth: int = 50

    def __post_init__(self):
        if self.stack is None:
            self.stack = []

    @property
    def depth(self) -> int:
        return len(self.stack)

    def log(self, msg: str):
        if self.verbose:
            print('  ' * self.depth + msg)


@dataclass
class MatchOptions(GenerateOptions):
    words: Sequence[str] = None
    start: int = 0
    cache: Dict[Tuple['None', int], 'MatchResult'] = None

    def __post_init__(self):
        super().__post_init__()
        if self.words is None:
            raise Exception("Missing argument: 'words'")
        if self.cache is None:
            self.cache = {}

    @property
    def next_word(self) -> Optional[str]:
        if self.start < len(self.words):
            return self.words[self.start]
        else:
            return None


@dataclass
class MatchResult:
    node: 'Node'
    start: int
    end: int
    children: Sequence['MatchResult'] = None

    def __hash__(self):
        return hash(id(self))

    def pprint(self, words, *, depth=0):
        if self.children is None:
            words_text = ' '.join(words[self.start: self.end])
            if isinstance(self.node, LiteralNode):
                print('  ' * depth + words_text)
            else:
                print('  ' * depth + f"{self.node.name}: {words_text}")
        else:
            print('  ' * depth + f"{self.node.name}:")
            for child in self.children:
                child.pprint(words, depth=depth+1)


class Node:
    def __init__(self, name: str):
        self.name = name or '<UNLABELED>'

    def __repr__(self):
        return f'<{self.__class__.__name__} name={self.name!r}>'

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
            options.log(f"Generating: {self.name}")
        options.stack.append(self)
        try:
            yield from self._generate(options)
        finally:
            popped = options.stack.pop()
            assert popped is self

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        raise NotImplementedError

    def fullmatch(self, options: MatchOptions = None, **kwargs) -> Set[MatchResult]:
        return self.match(options, fullmatch=True, **kwargs)

    def match(self, options: MatchOptions = None, fullmatch=False, **kwargs) -> Set[MatchResult]:
        if options is None:
            options = MatchOptions(**kwargs)
        elif isinstance(options, (list, tuple)):
            options = MatchOptions(words=tuple(options), **kwargs)
        if options.verbose:
            options.log(f"Matching: {self.name} at {options.start}")

        if options.next_word is None:
            if options.verbose:
                options.log("...end of words!")
            return set()

        cache_key = (self, options.start)
        if cache_key in options.cache:
            if options.verbose:
                options.log("...found in cache!")
            return options.cache[cache_key]

        # TODO: figure out whether we can add our matches to the cache
        # right now as an empty set, so we can get cache hits while recursing,
        # and then populate our set of matches once we know what the matches
        # are below.
        # The issue with this would be if there's a cache hit before cache
        # entry is fully populated, and some logic tries to look inside the
        # cache entry...

        options.stack.append(self)
        try:
            if options.depth >= options.max_depth:
                raise Exception(f"Stack hit max depth {options.max_depth} while matching {self.name}")
            matches = self._match(options)
            if fullmatch:
                # Only retain full matches, not partial ones
                end = len(options.words)
                matches = {match for match in matches
                    if match.end == end}
            if options.verbose and matches:
                options.log(f"...found {len(matches)} matches!")
            options.cache[cache_key] = matches
            return matches
        finally:
            popped = options.stack.pop()
            assert popped is self

    def _match(self, options: MatchOptions) -> Set[MatchResult]:
        raise NotImplementedError


class MultiNode(Node):
    def __init__(self, name: str, children: Iterable[Node] = ()):
        super().__init__(name)
        self.children = tuple(Node.coerce(child) for child in children)

    def extend(self, *children):
        self.children += tuple(Node.coerce(child) for child in children)


class LiteralNode(Node):
    def __init__(self, word: str):
        super().__init__(f'<LITERAL: {word!r}>')
        self.word = word

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        if options.verbose:
            options.log(f"Word: {self.word!r}")
        yield self.word

    def _match(self, options: MatchOptions) -> Set[MatchResult]:
        word = options.next_word
        if word == self.word:
            if options.verbose:
                options.log(f"Matched with: {word!r} <== !!!")
            return {MatchResult(
                node=self,
                start=options.start,
                end=options.start + 1,
            )}
        else:
            return set()


class LiteralOneOfNode(Node):
    def __init__(self, name: str, words: Iterable[str]):
        super().__init__(name)
        self.words = tuple(words)

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        yield choice(self.words)

    def _match(self, options: MatchOptions) -> Set[MatchResult]:
        word = options.next_word
        if word in self.words:
            if options.verbose:
                options.log(f"Matched with: {word!r} <== !!!")
            return {MatchResult(
                node=self,
                start=options.start,
                end=options.start + 1,
            )}
        else:
            return set()


class PassThroughNode(Node):
    def __init__(self, name: str, child: Node):
        super().__init__(name)
        self.child = Node.coerce(child)

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        yield from self.child.generate(options)

    def _match(self, options: MatchOptions) -> Set[MatchResult]:
        return self.child.match(options)


class WeightedNode(PassThroughNode):
    def __init__(self, child: Node, weight: int):
        super().__init__(f'<WEIGHT: {weight}>', child)
        self.weight = weight

    # MAYBE TODO: override _match?.. add MatchResult.weight or something?..


class MaxRecursionNode(PassThroughNode):
    def __init__(self, check_node: Node, max_recursion: int = 1, child: Node = None):
        super().__init__(f'<MAX_RECURSION: {max_recursion}>', child or check_node)
        self.check_node = check_node
        self.max_recursion = max_recursion

    def check_recursion(self, options: GenerateOptions) -> bool:
        recursion = sum(1 for node in options.stack if node is self.check_node)
        if options.verbose:
            options.log(f"Recursion level for {self.check_node.name}: {recursion} (max: {self.max_recursion})")
        ok = recursion < self.max_recursion
        if not ok and options.verbose:
            options.log(f"...so, skipping {self.child.name}")
        return ok

    def _match(self, options: MatchOptions) -> Set[MatchResult]:
        if self.check_recursion(options):
            return self.child.match(options)
        else:
            return set()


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

    def _match(self, options: MatchOptions) -> Set[MatchResult]:
        matches = set()
        for child in self.children:
            matches.update(child.match(options))
        return matches


class SeriesNode(MultiNode):
    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        for child in self.children:
            yield from child.generate(options)

    def _match(self, options: MatchOptions) -> Set[MatchResult]:
        stacks = [()]
        original_start = options.start
        try:
            for child in self.children:
                new_stacks = []
                for stack in stacks:
                    start = stack[-1].end if stack else options.start
                    options.start = start
                    for match in child.match(options):
                        new_stacks.append(stack + (match,))
                stacks = new_stacks
        finally:
            options.start = original_start
        return {
            MatchResult(
                node=self,
                start=stack[0].start,
                end=stack[-1].end,
                children=stack,
            )
            for stack in stacks
        }


VOWELS = 'aiueo'

SUBJ_PRONOUN = LiteralOneOfNode('SUBJ_PRONOUN', (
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

OBJ_PRONOUN = LiteralOneOfNode('OBJ_PRONOUN', (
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

NOUN = LiteralOneOfNode('NOUN', (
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

QUALIFIER = LiteralOneOfNode('QUALIFIER', (
    'the',
    'a',
    'no',
    'some',
    'all',
))

LOCATION = LiteralOneOfNode('LOCATION', (
    'here',
    'there',
    'nowhere',
    'everywhere',
    'somewhere',
))

QUALIFIED_NOUN = SeriesNode('QUALIFIED_NOUN', (QUALIFIER, NOUN))

SENTENCE = OneOfNode('SENTENCE')

QUOTED_SENTENCE = SeriesNode('QUOTED_SENTENCE', ('<<', SENTENCE, '>>'))

COMPLEX_NOUN = OneOfNode('COMPLEX_NOUN')
COMPLEX_NOUN.extend(
    WeightedNode(NOUN, 3),
    WeightedNode(QUALIFIED_NOUN, 3),
    MaxRecursionNode(QUOTED_SENTENCE),
)

SUBJ = OneOfNode('SUBJ', (
    SUBJ_PRONOUN,
    COMPLEX_NOUN,
))

OBJ = OneOfNode('OBJ', (
    OBJ_PRONOUN,
    LOCATION,
    COMPLEX_NOUN,
))

VERB_WORDS = (
    'is',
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

VERB = LiteralOneOfNode('VERB', VERB_WORDS)

def past_tense(verb: str) -> str:
    if verb == 'is':
        return 'was'
    last_letter = verb[-1]
    if last_letter in VOWELS:
        return verb + 'd'
    elif last_letter in 'tbd':
        return verb + last_letter + 'ed'
    else:
        return verb + 'ed'

PAST_VERB = LiteralOneOfNode('PAST_VERB', map(past_tense, VERB_WORDS))

def ongoing_tense(verb: str) -> str:
    if verb == 'is':
        return 'being'
    if len(verb) >= 2 and verb[-1] in VOWELS and verb[-2] not in VOWELS:
        # E.g. 'take' -> 'taking'
        verb = verb[:-1]
    elif verb[-1] in 'tbd':
        verb += verb[-1]
    return verb + 'ing'

ONGOING_VERB = LiteralOneOfNode('ONGOING_VERB', map(ongoing_tense, VERB_WORDS))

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

CONNECTOR_PUNCT = LiteralOneOfNode('CONNECTOR_PUNCT', (
    ',',
    ';',
    ':',
    '—',
))

CONNECTOR_WORD = LiteralOneOfNode('CONNECTOR_WORD', (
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

SENTENCE_WITH_ASIDE = SeriesNode('SENTENCE_WITH_ASIDE',
    (SENTENCE, '(', SENTENCE, ')'))

SENTENCE.extend(
    WeightedNode(SVO, 2),
    WeightedNode(SV, 2),
    MaxRecursionNode(SENTENCE, 3, CONNECTED_SENTENCE),
    MaxRecursionNode(SENTENCE_WITH_ASIDE, 1),
)

IMPERATIVE = SeriesNode('IMPERATIVE', (VERB, OBJ))

COMMAND = OneOfNode('COMMAND')

COMMAND_CONNECTOR_WORD = LiteralOneOfNode('COMMAND_CONNECTOR_WORD', (
    'and',
    'but',
    'however',
    'then',
))

COMMAND_CONNECTOR = OneOfNode('COMMAND_CONNECTOR', (
    COMMAND_CONNECTOR_WORD,
    CONNECTOR_PUNCT,
    SeriesNode(None, (CONNECTOR_PUNCT, COMMAND_CONNECTOR_WORD)),
))

CONNECTED_COMMAND = SeriesNode('CONNECTED_COMMAND', (
    COMMAND, COMMAND_CONNECTOR, COMMAND))

COMMAND.extend(
    IMPERATIVE,
    SeriesNode(None, ("please", IMPERATIVE)),
    SeriesNode(None, ("don't", IMPERATIVE)),
    MaxRecursionNode(COMMAND, 4, CONNECTED_COMMAND),
    SeriesNode(None, (IMPERATIVE, CONNECTOR, SENTENCE)),
)

COMMAND_OR_SENTENCE = OneOfNode('COMMAND_OR_SENTENCE', (
    COMMAND,
    SENTENCE,
))


def words_to_sentence(words: Iterable[str]) -> str:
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

def sentence_to_words(text: str) -> List[str]:
    words = text.split()
    # TODO: uncapitalize first letter, split punctuation, etc.
    # If possible, this should be the inverse of words_to_sentence.
    return words

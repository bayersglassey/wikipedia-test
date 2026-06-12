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

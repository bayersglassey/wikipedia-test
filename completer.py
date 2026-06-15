import re
from random import choice, randint
from typing import List, Dict, Tuple, Iterable, Sequence, Optional, Union
from dataclasses import dataclass
from collections import Counter
from itertools import count, islice

"""

    We've discovered that MaxRecursionNode renders cache keys invalid.

    ALTHOUGH ACTUALLY, I'M NOW SUSPICIOUS THAT EVEN WITHOUT MAX RECURSION
    NODE, OUR CACHE KEYS MIGHT HAVE EDGE CASES WHERE THEY'RE INVALID.
    Can we please prove whether the cache is a valid concept or not?!..

    Anyway, if we can't use MaxRecursionNode, how can we avoid infinite
    loops when parsing recursive nodes?..
    I think the issue arises when:
    * EXPR is a OneOfNode
    * One of its choices is a SeriesNode
    * The first child of the SeriesNode is EXPR again
    ...and the loop is this series of events:
    * We match EXPR at position i
        * We match SeriesNode at position i
            * We match EXPR at position i
    ...so basically, I think what we want is to keep track of which choices
    of EXPR we are already evaluating.
    So basically, a cache of (node, choice, start).

        EXPR = OneOfNode('EXPR')
        PAIR = SeriesNode('PAIR', (
            EXPR,
            EXPR,
        ))
        EXPR.extend('x', PAIR)

"""

"""

    Can we make generate() produce MatchResult instances?.. or lists thereof?..
    Or anyway, let's go back to the idea of using generators; but also, let's
    have it so that they can be run forwards or backwards from any point.
    That is, we could ask them what the next options are; and we can choose
    one of the options (or more generally, give a next word, and let it be
    matched or not).
    And then *that* gives us our "LLM without linear algebra" system.

"""


@dataclass
class BaseOptions:
    """Options used by recursive Node algorithms"""

    verbose: bool = False
    stats: bool = False

    max_depth: int = 100
    stack: List['Node'] = None

    calls: int = 0 # calls to .generate() or .match()

    def __post_init__(self):
        if self.stack is None:
            self.stack = []

    @property
    def depth(self) -> int:
        return len(self.stack)

    def log(self, msg: str):
        print('  ' * self.depth + msg)


# NOTE: usually, this is Tuple[int, 'Node'].
# However, some Node subclasses may override get_cache_key() and return a
# tuple with more fields, see e.g. MaxRecursionNode.
MatchCacheKey = tuple


@dataclass
class GenerateOptions(BaseOptions):
    """Options used by Node.generate()"""


@dataclass
class MatchOptions(BaseOptions):
    """Options used by Node.match()"""

    words: Sequence[str] = None
    start: int = 0
    include_literals: bool = True

    use_cache: bool = False
    cache: Dict[MatchCacheKey, List['MatchResult']] = None
    visited: Counter[MatchCacheKey] = None

    revisits: int = 0
    cache_checks: int = 0
    cache_hits: int = 0

    def __post_init__(self):
        super().__post_init__()
        if self.words is None:
            raise Exception("Missing argument: 'words'")
        if self.cache is None:
            self.cache = {}
        if self.visited is None:
            self.visited = Counter()

    @property
    def next_word(self) -> Optional[str]:
        if self.start < len(self.words):
            return self.words[self.start]
        else:
            return None


@dataclass
class MatchResult:
    """Result of matching a Node against a list of words.
    The results form a tree, matching the tree structure of the Node.
    In particular, a SeriesNode produces matches with one child per child
    of the SeriesNode."""

    node: 'Node'

    # The words we were parsed from.
    words: Sequence[str]

    # Start & end indices into the list of words we were parsed from.
    # That is, words[self.start:self.end] is the sublist of words we
    # matched.
    start: int
    end: int

    # If not self.children, this is a leaf node.
    children: Sequence['MatchResult'] = None

    def __hash__(self):
        return hash(id(self))

    def pprint(self, *, depth=0):
        if not self.children:
            # Leaf node
            words_text = ' '.join(self.words[self.start: self.end])
            if isinstance(self.node, LiteralNode):
                print('  ' * depth + words_text)
            else:
                print('  ' * depth + f"{self.node.name}: {words_text}")
        else:
            # Non-leaf node
            print('  ' * depth + f"{self.node.name}:")
            for child in self.children:
                child.pprint(depth=depth+1)

    def prettystring(self, *, open='(', close=')', sep=' ') -> str:
        def recurse(node, depth=0):
            if not node.children:
                # Leaf node
                return sep.join(node.words[node.start: node.end])
            else:
                # Non-leaf node
                parts = []
                for child in node.children:
                    part = recurse(child, depth+1)
                    if child.end - child.start > 1:
                        part = open + part + close
                    parts.append(part)
                return ' '.join(parts)
        return recurse(self)


class Node:
    """Node of a recursive language definition.
    The base class is Node, and there are subclasses for various kinds of
    leaf node (e.g. LiteralNode) and branch node (e.g. OneOfNode, SeriesNode).

    A Node can be used in two main ways:
        * Generating a random sentence of the language with Node.generate()
        * Matching a list of words against the language with Node.match()

    Example:

        We are going to define a language of simple math expressions.
        >>> VARIABLE = OneOfLiteralNode('VARIABLE', ('x', 'y', 'z'))
        >>> NUMBER = OneOfLiteralNode('NUMBER', ('1', '2', '3'))
        >>> BINARY_OP = OneOfLiteralNode('BINARY_OP', ('+', '-', '*'))

        We are defining EXPR without any children here, so that it can be
        recursive: its children will refer to it.
        We will therefore add its children later, after they've been defined.
        >>> EXPR = OneOfNode('EXPR')

        >>> BINARY_EXPR = SeriesNode('BINARY_EXPR', (
        ...     EXPR,
        ...     BINARY_OP,
        ...     EXPR,
        ... ))

        We now use .extend() to populate the children of EXPR.
        Note the MaxRecursionNode, used to limit how many BINARY_EXPR nodes
        can appear in a single chain of a valid parse tree.
        >>> EXPR.extend(
        ...     VARIABLE,
        ...     NUMBER,
        ...     MaxRecursionNode(BINARY_EXPR, 4),
        ... )

        Now we have a language definition whose root node is EXPR.
        We can use it to randomly generate simple math expressions:
        >>> from random import seed; seed(10)
        >>> for i in range(5):
        ...     print(f"Example {i+1}: " + ' '.join(EXPR.generate()))
        Example 1: y - x - 2
        Example 2: x * 2
        Example 3: x
        Example 4: 1 - z
        Example 5: 2

        ...and we can match math expressions against it, returning a set of
        possible matches:
        >>> len(EXPR.fullmatch('1 + 2'.split()))
        1
        >>> len(EXPR.fullmatch('+ -'.split()))
        0
        >>> len(EXPR.fullmatch('x + y + z'.split()))
        2

        Each match is essentially a parse tree.
        These trees can be visualized in a couple of ways; the simplest
        is match.prettystring:
        >>> words = 'x + y + z'.split()
        >>> for i, match in enumerate(EXPR.fullmatch(words)):
        ...     print(f"Match {i+1}: " + match.prettystring())
        Match 1: x + (y + z)
        Match 2: (x + y) + z

        ...a more complex parse tree visualization is given by match.pprint:
        >>> words = 'x + y + z'.split()
        >>> for i, match in enumerate(EXPR.fullmatch(words)):
        ...     print(f"=== Match {i+1}:")
        ...     match.pprint()
        === Match 1:
        BINARY_EXPR:
          VARIABLE: x
          BINARY_OP: +
          BINARY_EXPR:
            VARIABLE: y
            BINARY_OP: +
            VARIABLE: z
        === Match 2:
        BINARY_EXPR:
          BINARY_EXPR:
            VARIABLE: x
            BINARY_OP: +
            VARIABLE: y
          BINARY_OP: +
          VARIABLE: z

    """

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

    def get_cache_key(self, options: BaseOptions) -> MatchCacheKey:
        # NOTE: may be overridden by subclasses!..
        return (options.start, self)

    def generate(self, options: GenerateOptions = None, **kwargs) -> List[str]:
        if options is None:
            options = GenerateOptions(**kwargs)
        options.calls += 1
        if options.verbose:
            msg = f"Generating: {self.name}"
            if options.stats:
                msg += f" (calls={options.calls})"
            options.log(msg)
        options.stack.append(self)
        try:
            return list(self._generate(options))
        finally:
            popped = options.stack.pop()
            assert popped is self

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        raise NotImplementedError

    def fullmatch(self, options: MatchOptions = None, **kwargs) -> List[MatchResult]:
        return self.match(options, fullmatch=True, **kwargs)

    def match(self, options: MatchOptions = None, fullmatch=False, **kwargs) -> List[MatchResult]:
        if options is None:
            options = MatchOptions(**kwargs)
        elif isinstance(options, (list, tuple)):
            options = MatchOptions(words=tuple(options), **kwargs)
        options.calls += 1
        if options.verbose:
            msg = f"Matching: {self.name} at {options.start}"
            if options.stats:
                msg += (
                    ' ('
                    f"calls={options.calls}, "
                    f"revisits={options.revisits}, "
                    f"cache_checks={options.cache_checks}, "
                    f"cache_hits={options.cache_hits}"
                    ')'
                )
            options.log(msg)

        if options.next_word is None:
            if options.verbose:
                options.log("...end of words!")
            return []

        cache_key = self.get_cache_key(options)

        if options.stats:
            if cache_key in options.visited:
                options.revisits += 1
            options.visited[cache_key] += 1

        if options.use_cache:
            options.cache_checks += 1
            if cache_key in options.cache:
                options.cache_hits += 1
                matches = options.cache[cache_key]
                if options.verbose:
                    options.log(f"...found {len(matches)} matches from cache!")
                return matches

        options.stack.append(self)
        try:
            if options.depth >= options.max_depth:
                raise Exception(f"Stack hit max depth {options.max_depth} while matching {self.name}")
            matches = self._match(options)
            if options.use_cache and cache_key not in matches:
                options.cache[cache_key] = matches
            if fullmatch:
                # Only retain full matches, not partial ones
                end = len(options.words)
                matches = [match for match in matches
                    if match.end == end]
            if options.verbose and matches:
                options.log(f"...found {len(matches)} matches!")
            return matches
        finally:
            popped = options.stack.pop()
            assert popped is self

    def _match(self, options: MatchOptions) -> List[MatchResult]:
        raise NotImplementedError

    def pprint_matches(self, words: List[str], *, oneline=False, **kwargs):
        for i, match in enumerate(self.fullmatch(words, **kwargs)):
            if oneline:
                print(f"Match {i+1}: " + match.prettystring())
            else:
                print(f"=== Match {i+1}:")
                match.pprint()


class MultiNode(Node):
    """Base class for nodes with children"""

    def __init__(self, name: str, children: Iterable[Node] = ()):
        super().__init__(name)
        self.children = tuple(Node.coerce(child) for child in children)

    def extend(self, *children):
        self.children += tuple(Node.coerce(child) for child in children)


class LiteralNode(Node):
    """Node which matches a single, specific word"""

    def __init__(self, word: str):
        super().__init__(f'<LITERAL: {word!r}>')
        self.word = word

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        if options.verbose:
            options.log(f"Word: {self.word!r}")
        yield self.word

    def _match(self, options: MatchOptions) -> List[MatchResult]:
        word = options.next_word
        if word == self.word:
            if options.verbose:
                options.log(f"Matched with: {word!r} <== !!!")
            return [MatchResult(
                node=self,
                words=options.words,
                start=options.start,
                end=options.start + 1,
            )]
        else:
            return []


class OneOfLiteralNode(Node):
    """Node which matches one of a set of specific words"""

    def __init__(self, name: str, words: Iterable[str]):
        super().__init__(name)
        self.words = tuple(words)

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        yield choice(self.words)

    def _match(self, options: MatchOptions) -> List[MatchResult]:
        word = options.next_word
        if word in self.words:
            if options.verbose:
                options.log(f"Matched with: {word!r} <== !!!")
            return [MatchResult(
                node=self,
                words=options.words,
                start=options.start,
                end=options.start + 1,
            )]
        else:
            return []


class RegexNode(Node):
    """Node which matches words against a regex

        >>> NUMBER = RegexNode('NUMBER', r'-?[1-9][0-9]*')

        >>> len(NUMBER.fullmatch(['120']))
        1
        >>> len(NUMBER.fullmatch(['-120']))
        1
        >>> len(NUMBER.fullmatch(['012']))
        0
        >>> len(NUMBER.fullmatch(['hello']))
        0

        >>> from random import seed; seed(20)
        >>> for i in range(5):
        ...     print(f"Example {i+1}: " + ' '.join(NUMBER.generate()))
        Example 1: 61
        Example 2: -41
        Example 3: -71
        Example 4: -5
        Example 5: 9

    """

    def __init__(self, name: str, pattern: Union[str, re.Pattern]):
        super().__init__(name)
        self.pattern = re.compile(pattern)

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        import sre_yield
        if options.verbose:
            options.log(f"Regex: {self.pattern}")
        possible_words = sre_yield.AllStrings(self.pattern.pattern)
        for word in islice(possible_words, randint(1, 50)): pass
        yield word

    def _match(self, options: MatchOptions) -> List[MatchResult]:
        word = options.next_word
        if self.pattern.fullmatch(word):
            if options.verbose:
                options.log(f"Matched with: {word!r} <== !!!")
            return [MatchResult(
                node=self,
                words=options.words,
                start=options.start,
                end=options.start + 1,
            )]
        else:
            return []


class PassThroughNode(Node):
    """Base class for nodes which wrap a single child node"""

    def __init__(self, name: str, child: Node):
        super().__init__(name)
        self.child = Node.coerce(child)

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        yield from self.child.generate(options)

    def _match(self, options: MatchOptions) -> List[MatchResult]:
        return self.child.match(options)


class WeightedNode(PassThroughNode):
    """Node which wraps a single child node, "weighting" it, i.e.
    increasing the probability that it will be chosen by OneOfNode"""

    def __init__(self, child: Node, weight: int):
        super().__init__(f'<WEIGHT: {weight}>', child)
        self.weight = weight

    # MAYBE TODO: override _match?.. add MatchResult.weight or something?..


class MaxRecursionNode(Node):
    """Node which limits the amount of recursion.

    Example:

        Simple recursive language, limited to 2 levels of recursion.
        That is, there can be at most 2 instances of EXPR above REC in
        a parse tree.
        >>> EXPR = OneOfNode('EXPR')
        >>> EXPR.extend(
        ...     'x',
        ...     MaxRecursionNode(EXPR, 2, SeriesNode('REC', ('rec', EXPR))),
        ... )

        One and two instances of REC in the parse tree are okay...
        >>> EXPR.pprint_matches('rec x'.split(), oneline=True)
        Match 1: rec x
        >>> EXPR.pprint_matches('rec rec x'.split(), oneline=True)
        Match 1: rec (rec x)

        ...but not 3 instances of REC!
        >>> EXPR.pprint_matches('rec rec rec x'.split(), oneline=True)

    """

    def __init__(self, check_node: Node, max_recursion: int = 1, child: Node = None):
        super().__init__(f'<MAX_RECURSION: {max_recursion}>')
        self.check_node = check_node
        self.max_recursion = max_recursion
        self.child = child or check_node

    def get_recursion(self, options: BaseOptions) -> int:
        return sum(1 for node in options.stack if node is self.check_node)

    def get_cache_key(self, options: BaseOptions) -> MatchCacheKey:
        # Overriding Node.get_cache_key
        # NOTE: THIS DOES NOT SUFFICE!..
        # We can't just override MaxRecursiveNode.get_cache_key(), we need
        # every node's cache key to include enough information for all that
        # node's children.
        # So, if MaxRecursiveNode is to be allowed, then every node needs to
        # include in its cache key: a count of all nodes in the stack.
        # Which is... kind of ridiculous.
        # See also: notes/max_recursion_invalidates_cache_keys.txt
        return (options.start, self, self.get_recursion(options))

    def check_recursion(self, options: BaseOptions) -> bool:
        recursion = self.get_recursion(options)
        if options.verbose:
            options.log(f"Recursion level for {self.check_node.name}: {recursion} (max: {self.max_recursion})")
        ok = recursion <= self.max_recursion
        if not ok and options.verbose:
            options.log(f"...so, skipping {self.child.name}")
        return ok

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        if self.check_recursion(options):
            yield from self.child.generate(options)

    def _match(self, options: MatchOptions) -> List[MatchResult]:
        if self.check_recursion(options):
            return self.child.match(options)
        else:
            return []


class OneOfNode(MultiNode):
    """Node which represents a set of possible child nodes"""

    def get_choices(self, options: GenerateOptions) -> Iterable[Node]:
        choices = []
        for child in self.children:
            if isinstance(child, WeightedNode):
                for i in range(child.weight):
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

    def _match(self, options: MatchOptions) -> List[MatchResult]:
        matches = []
        for child in self.children:
            matches.extend(child.match(options))
        return matches


class RepeatNode(MultiNode):
    """Node which represents repeated matching of a child node.

        A node which matches sequences of between 2 and 3 'x's:
        >>> NODE = RepeatNode('NODE', 'x', 2, 3)
        >>> len(NODE.fullmatch('x'.split()))
        0
        >>> len(NODE.fullmatch('x x'.split()))
        1
        >>> len(NODE.fullmatch('x x x'.split()))
        1
        >>> len(NODE.fullmatch('x x x x'.split()))
        0

        >>> from random import seed; seed(10)
        >>> for i in range(5):
        ...     print(f"Example {i+1}: " + ' '.join(NODE.generate()))
        Example 1: x x
        Example 2: x x x
        Example 3: x x x
        Example 4: x x
        Example 5: x x

    """

    def __init__(self, name: str, child: Node, min_reps: int = 1, max_reps: Optional[int] = None):
        super().__init__(name)
        self.child = Node.coerce(child)
        self.min_reps = min_reps
        self.max_reps = max_reps

    def _match(self, options: MatchOptions) -> List[MatchResult]:
        matches = []
        stacks = [()]
        original_start = options.start
        try:
            for rep in count(1):
                if not stacks:
                    break
                if self.max_reps is not None and rep > self.max_reps:
                    break
                new_stacks = []
                for stack in stacks:
                    start = stack[-1].end if stack else options.start
                    options.start = start
                    for match in self.child.match(options):
                        new_stacks.append(stack + (match,))
                if rep >= self.min_reps:
                    matches.extend(MatchResult(
                        node=self,
                        words=options.words,
                        start=stack[0].start,
                        end=stack[-1].end,
                        children=stack,
                    ) for stack in new_stacks)
                stacks = new_stacks
        finally:
            options.start = original_start
        return matches

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        reps = randint(self.min_reps, self.max_reps or 5)
        for i in range(reps):
            yield from self.child.generate(options)


class SeriesNode(MultiNode):
    """Node which represents a consecutive series of child nodes"""

    def _generate(self, options: GenerateOptions) -> Iterable[str]:
        for child in self.children:
            yield from child.generate(options)

    def _match(self, options: MatchOptions) -> List[MatchResult]:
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
        return [MatchResult(
            node=self,
            words=options.words,
            start=stack[0].start,
            end=stack[-1].end,
            children=stack if options.include_literals else [
                child for child in stack
                if not isinstance(child.node, LiteralNode)],
        ) for stack in stacks]


class SimpleMathExample:
    """Defines a simple language of math expressions, for testing purposes"""

    VARIABLE = OneOfLiteralNode('VARIABLE', ('x', 'y', 'z'))
    NUMBER = OneOfLiteralNode('NUMBER', ('1', '2', '3'))
    BINARY_OP = OneOfLiteralNode('BINARY_OP', ('+', '-', '*'))
    EXPR = OneOfNode('EXPR')
    BINARY_EXPR = SeriesNode('BINARY_EXPR', (
        EXPR,
        BINARY_OP,
        EXPR,
    ))
    EXPR.extend(
        VARIABLE,
        NUMBER,
        MaxRecursionNode(BINARY_EXPR, 4),
    )

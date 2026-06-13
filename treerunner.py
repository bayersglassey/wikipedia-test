from typing import Union

from completer import *

"""

    Currently, TreeRunner basically just stores:
    * actions
    * verbosity
    * depth
    * custom state (e.g. CalculatorRunner.vars)

    Currently, the actions live on the class.
    (Which makes sense, that's how we define them!)
    But we can't switch actions easily.
    Maybe we should separate the runner (verbosity+depth) from the action
    definitions?..
    In fact, the verbosity+depth should probably live on a TreeRunnerOptions
    dataclass, like we do for GenerateOptions and MatchOptions.
    And then... is there a stack?.. if so, of what?.. actions?..
    Maybe, but also I think we want a stack of... languages.
    Not languages, but like: when parsing natural language, we want to be
    able to handle stuff like "reverse the list" in different contexts:
    sometimes we want that to reverse a list right now, and sometimes we
    want it to generate code, etc, right?..
    So I think we want:

        language.eval(match, options)

    ...and when defining a language class,

        class MyLanguage(BaseLanguage):

            @action('REVERSE')
            def do_reverse(self, match, options):
                # We can evaluate a child node with ourself...
                self.eval(match.children[0], options)

                # ...but we can also evaluate it with a totally different
                # language!..
                other_language.eval(match.children[0], options)

    ...does that make sense?
    Also, currently we're mapping matches to actions purely based on
    match.name, but we might want support for structural mapping.
    Errrr except the whole point of node names is that the nodes encode
    the structure already.
    So like, what are our use cases here?..

        QUALIFIED_NOUN = SeriesNode('QUALIFIED_NOUN', (QUALIFIER, NOUN))

    ...maybe we want to match different qualifiers?..

        @action(QUALIFIED_NOUN, ('the', ANY))

    ...oof, heck no.
    So never mind, let's just keep matching on nodes.

    SO WHAT'S THE TERMINOLOGY THEN?.. "runner" or "language"?..
    In fact, shouldn't it be something like "evaluator"?..

    OH SHOOT AND WHAT ABOUT CUSTOM STATE?..
    Like CalculatorRunner.vars.
    But for natural language, we're gonna want... like... ontology or
    semantics or whatever.
    Like, a list of all "referents" so far.
    So that "a/an" can introduce a new referent, and "the" can refer to
    an existing one.
    And then, if one language/runner can call another, and the options are
    where all the state lives, then... I guess that's fine, it just means
    we need to use a custom options class?

    So like, each TreeRunner/TreeEvaluator subclass can expect its options
    to be of a particular TreeRunnerOptions subclass?..
    I think that makes sense.

    Ahhhh okay, and I think we could probably think of each "evaluator" as
    being a function call.
    Like, for the current CalculatorRunner, really each of its actions can
    be classified according to whether it's evaluating expressions or
    statements.
    So we could probably split CalculatorRunner into ExprEvaluator and
    StmtEvaluator, or whatever.
    So like, in StmtEvaluator, you might have:

        @action('SET')
        def do_set(self, match: MatchResult):
            varname = match.words[match.children[1].start]
            self.vars[varname] = ExprEvaluator().eval(match.children[3])

            # Errrr...
            # ExprEvaluator().eval(match) ???
            # ExprEvaluator.eval(match) ???
            # ExprEvaluator(match) ???
            # ExprEvaluator(match).value ??? <== Probably this

    And in natural language, we would have e.g. an evaluator for trying to
    extract a reference.
    Like, given 'Please eat that', the system should presumably see that it's
    a command, in the form VO, so then one evaluator is used to see if we know
    how to 'eat', and another is used to find the reference for 'that'.

    Can we make a simple "adventure game" kind of thing?
    There are objects.
    Objects can have slots, e.g. "on", "under", "in".
    Objects have a size, and slots have a size.
    Each object has a current location... which is itself a slot?..
    Or are there rooms/areas separate from slots?..

    ^ Is that so interesting, though?.. it kind of assumes that the game will
    have all possible referents in it, so user's language can't "create" new
    ones.
    But that's part of the fun of language: I can say "imagine there are 2
    balls. One is red, the other is green."
    Or, "yesterday at work, there were 2 balls. One was red, the other was
    green."
    And what does that do?.. it creates a scene, "imagine" or "yesterday at
    work".
    And then populates the scene.
    "There was a ball" doesn't cause the ball to pop into existence; rather,
    it means we discover there was already a ball.
    So, we shouldn't move things around within the scene; rather, we're
    constantly adding *new* information.
    There could be events: "at one point, I picked up the green ball. At
    another point, I picked up the red ball."
    Which of those events happened first?.. we don't know yet.
    So it's like a logic: we add more and more facts, and hopefully they
    never contradict one another.
    If they do... the scene is "ruined". But we could start another one.

    So okay, can we look at a temporal logic, or something?

    Some balls: a set.
    A ball: an atom.
    Some green balls: a set to which a predicate is applied.
    One of the green balls: an atom has been called into existence, from an
    existing set; and it inherits all predicates of the set.
    Some of the green balls had pink stripes: a subset has been called into
    existence.
    So, we need atoms, and sets, and events, and a "happened after" relation
    between events, for which cycles are impossible (i.e. invalidate the
    scene).
    There are some "global atoms", like "me".
    An event might be: I ate the food, i.e. e1 = eat(me, a1), where eat is
    a "constructor".
    I kicked the ball... then I did it again. Two events! So like,
        e1 = kick(me, ball)
        e2 = kick(me, ball)
        e1 != e2
    An event has an associated verb, and optional subject, object, etc.
    I guess one "slot" for each word like "in", "to", "behind", etc?..
    "I kicked the ball through the window, out the door, through the hoop"
    ...ah, to "through"s. Ummmm well ok.

    And can we map that sort of thing onto code?.. that would be cool.
    "After having reversed the list, please append x to it."
    I think it's like we're building a function... "don't append x" should
    find the line of code where we were previously appending x, and delete
    that line of code. Etc.
    We're adding/removing/changing lines of code.

"""


class TreeRunner:

    def __init__(self, *, verbose: bool = False):
        self.verbose = verbose
        self._depth = 0

    def log(self, msg: str):
        if self.verbose:
            print('  ' * self._depth + msg)

    def __init_subclass__(cls):
        cls._tree_runner_actions = actions = {}
        for k, v in vars(cls).items():
            node_or_name = getattr(v, '_tree_runner_node_or_name', None)
            if node_or_name:
                actions[node_or_name] = v

    def eval(self, match: MatchResult):
        node = match.node
        name = node.name
        actions = self._tree_runner_actions
        action = actions.get(node) or actions.get(name)
        if action is None:
            raise Exception(f"No action for {name} in runner: {self}")

        self.log(f"Evaluating {name}")
        self._depth += 1
        try:
            return action(self, match)
        finally:
            self._depth -= 1


def action(node_or_name: Union[Node, str]):
    def decorator(func):
        func._tree_runner_node_or_name = node_or_name
        return func
    return decorator


class CalculatorLanguage:
    """Defines a simple "desk calculator" language, for testing purposes.
    The root node of the language is BLOCK.

        >>> CalculatorLanguage.BLOCK.pprint_matches(
        ...     'set x = 0 for y from 0 to 2 do set x = x + y done'.split(),
        ...     oneline=True)
        Match 1: (set x = 0) (for y from 0 to 2 do ((set x = (x + y))) done)

    """

    VARNAMES = ('x', 'y', 'z')

    LITERAL = OneOfLiteralNode('LITERAL', ('-2', '-1', '0', '1', '2'))
    VARIABLE = OneOfLiteralNode('VARIABLE', VARNAMES)
    BINARY_OP = OneOfLiteralNode('BINARY_OP', ('+', '-'))
    VALUE = OneOfNode('VALUE', (LITERAL, VARIABLE))
    EXPR = OneOfNode('EXPR')
    BINARY_EXPR = SeriesNode('BINARY_EXPR', (VALUE, BINARY_OP, EXPR))
    EXPR.extend(VALUE, BINARY_EXPR)
    STMT = OneOfNode('STMT')
    BLOCK = RepeatNode('BLOCK', STMT)
    STMT.extend(
        SeriesNode('PRINT', ('print', EXPR)),
        SeriesNode('SET', ('set', VARIABLE, '=', EXPR)),
        SeriesNode('FOR', (
            'for', VARIABLE, 'from', EXPR, 'to', EXPR,
            'do', BLOCK, 'done',
        )),
    )

    PROG1 = """
        set x = 0
        for y from 1 to 2 + 2 + 1 do
            set x = x + y
            print x
        done
    """


class CalculatorRunner(TreeRunner):
    """Example TreeRunner subclass, implementing the behaviour of programs
    whose syntax is defined by CalculatorLanguage.

        >>> runner = CalculatorRunner()
        >>> runner.run(CalculatorLanguage.PROG1)
        Calculator says: 1
        Calculator says: 3
        Calculator says: 6
        Calculator says: 10
        Calculator says: 15

    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.vars = {k: 0 for k in CalculatorLanguage.VARNAMES}

    def run(self, prog: str):
        words = prog.split()
        matches = CalculatorLanguage.BLOCK.fullmatch(
            words, include_literals=False)
        if not matches:
            raise Exception("Couldn't parse calculator program")
        match = matches[0]
        self.eval(match)

    @action('LITERAL')
    def do_literal(self, match: MatchResult):
        return int(match.words[match.start])

    @action('VARIABLE')
    def do_variable(self, match: MatchResult):
        varname = match.words[match.start]
        return self.vars[varname]

    @action('BINARY_EXPR')
    def do_binary_expr(self, match: MatchResult):
        x = self.eval(match.children[0])
        op = match.words[match.children[1].start]
        y = self.eval(match.children[2])
        func = {
            '+': lambda x, y: x + y,
            '-': lambda x, y: x - y,
        }[op]
        return func(x, y)

    @action('PRINT')
    def do_print(self, match: MatchResult):
        value = self.eval(match.children[0])
        print(f"Calculator says: {value}")

    @action('SET')
    def do_set(self, match: MatchResult):
        varname = match.words[match.children[0].start]
        self.vars[varname] = self.eval(match.children[1])

    @action('FOR')
    def do_for(self, match: MatchResult):
        # for VAR from I to J do BLOCK done
        varname = match.words[match.children[0].start]
        i = self.eval(match.children[1])
        j = self.eval(match.children[2])
        for value in range(i, j + 1):
            self.vars[varname] = value
            self.eval(match.children[3])

    @action('BLOCK')
    def do_stmt_pair(self, match: MatchResult):
        for child in match.children:
            self.eval(child)

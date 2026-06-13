from typing import Union

from completer import *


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
            name = getattr(v, '_tree_runner_action', None)
            if name:
                actions[name] = v

    def eval(self, match: MatchResult, words: List[str]):
        name = match.node.name
        action = self._tree_runner_actions.get(name)
        if action is None:
            raise Exception(f"No action for {name}")

        self.log(f"Evaluating {name}")
        self._depth += 1
        try:
            return action(self, match, words)
        finally:
            self._depth -= 1


def action(node: Union[Node, str]):
    if isinstance(node, Node):
        name = node.name
    elif isinstance(node, str):
        name = node
    else:
        raise TypeError(type(node))
    def decorator(func):
        func._tree_runner_action = name
        return func
    return decorator


class CalculatorLanguage:
    """Defines a simple "desk calculator" language, for testing purposes"""

    VARNAMES = ('x', 'y', 'z')

    LITERAL = OneOfLiteralNode('LITERAL', ('-2', '-1', '0', '1', '2'))
    VARIABLE = OneOfLiteralNode('VARIABLE', VARNAMES)
    BINARY_OP = OneOfLiteralNode('BINARY_OP', ('+', '-', '*'))
    EXPR = OneOfNode('EXPR')
    BINARY_EXPR = SeriesNode('BINARY_EXPR', (EXPR, BINARY_OP, EXPR))
    EXPR.extend(
        VARIABLE,
        LITERAL,
        MaxRecursionNode(EXPR, 10, BINARY_EXPR),
    )
    STMT = OneOfNode('STMT')
    STMT.extend(
        SeriesNode('PRINT', ('print', EXPR)),
        SeriesNode('SET', ('set', VARIABLE, '=', EXPR)),
        SeriesNode('FOR', (
            'for', VARIABLE, 'from', EXPR, 'to', EXPR,
            'do', STMT, 'done',
        )),
        MaxRecursionNode(STMT, 10, SeriesNode('STMT_PAIR', (STMT, STMT))),
    )

    PROG1 = """
        set x = 0
        for y from 1 to 2 + 2 + 1 do
            set x = x + y
            print x
        done
    """


class CalculatorRunner(TreeRunner):
    """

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
        matches = CalculatorLanguage.STMT.fullmatch(words)
        if not matches:
            raise Exception("Couldn't parse calculator program")
        self.eval(matches[0], words)

    @action('LITERAL')
    def do_literal(self, match: MatchResult, words: List[str]):
        return int(words[match.start])

    @action('VARIABLE')
    def do_variable(self, match: MatchResult, words: List[str]):
        varname = words[match.start]
        return self.vars[varname]

    @action('BINARY_EXPR')
    def do_binary_expr(self, match: MatchResult, words: List[str]):
        x = self.eval(match.children[0], words)
        op = words[match.children[1].start]
        y = self.eval(match.children[2], words)
        func = {
            '+': lambda x, y: x + y,
            '-': lambda x, y: x - y,
            '*': lambda x, y: x * y,
        }[op]
        return func(x, y)

    @action('PRINT')
    def do_print(self, match: MatchResult, words: List[str]):
        value = self.eval(match.children[1], words)
        print(f"Calculator says: {value}")

    @action('SET')
    def do_set(self, match: MatchResult, words: List[str]):
        varname = words[match.children[1].start]
        self.vars[varname] = self.eval(match.children[3], words)

    @action('FOR')
    def do_for(self, match: MatchResult, words: List[str]):
        # for VAR from I to J do STMT done
        varname = words[match.children[1].start]
        i = self.eval(match.children[3], words)
        j = self.eval(match.children[5], words)
        for value in range(i, j + 1):
            self.vars[varname] = value
            self.eval(match.children[7], words)

    @action('STMT_PAIR')
    def do_stmt_pair(self, match: MatchResult, words: List[str]):
        self.eval(match.children[0], words)
        self.eval(match.children[1], words)

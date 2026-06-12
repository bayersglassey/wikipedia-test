import re
from functools import wraps


_depth = 0
_verbose = False
_funcname = None
def _log(msg):
    if _verbose:
        print('  ' * _depth + msg)


CUR_FUNC = '_CUR_FUNC'


def instrument(func):
    func_name = func.__name__
    @wraps(func)
    def wrapped(*args, **kwargs):
        global _depth
        args_text_parts = []
        for arg in args:
            args_text_parts.append(repr(arg))
        for key, arg in kwargs.items():
            args_text_parts.append(f"{k}={arg!r}")
        _log(f"Calling: {func_name}({', '.join(args_text_parts)})")
        _depth += 1
        try:
            value = func(*args, **kwargs)
        except Exception as ex:
            _depth -= 1
            _log(f"...error bubbling up from {func_name}: {ex}")
            raise
        else:
            _depth -= 1
            _log(f"...returning from {func_name} with: {value!r}")
        return value
    return wrapped


@instrument
def is_even(x):
    return x % 2 == 0

@instrument
def is_even(x):
    while x > 0:
        x -= 1
    return x == 0

@instrument
def fac(n):
    if n <= 1:
        return 1
    return n * fac(n - 1)

@instrument
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)


NUMBERS = {
    'zero': 0,
    'no': 0,
    'one': 1,
    'a': 1,
    'an': 1,
    'the': 1,
    'two': 2,
    'three': 3,
}
NTH_NUMBERS = ('first', 'second', 'third', 'fourth')
ARGNAMES = ('x', 'y', 'z')

@instrument
def parse_number(text):
    if re.match(r'-?\d+', text):
        return int(text)
    elif text in NUMBERS:
        return NUMBERS[text]
    else:
        raise Exception(f"Can't parse as a number: {text!r}")

@instrument
def parse_arg(line: str):
    line = line.strip()
    if match := re.match(r'it ', line):
        return ARGNAMES[0], line[match.end():]
    elif match := re.match('|'.join(ARGNAMES), line):
        return match.group(1), line[match.end():]
    elif match := re.match(r'(the )?({"|".join(NTH_NUMBERS)})? *number', line):
        n = match.group(2) or 'first'
        n = NTH_NUMBERS.index(n)
        return ARGNAMES[n], line[match.end():]
    else:
        return None

@instrument
def parse_value(line: str):
    line = line.strip()
    if match := re.match(r'-?\d+', line):
        return int(match.group()), line[match.end():]
    elif match := re.match(r"(the function|\w+) passed", line):
        line = line[match.end():]
        name = match.group(1)
        if name == 'the function':
            name = CUR_FUNC
        expr, line = parse_expr(line)
        return f'{name}({expr})', line
    elif result := parse_arg(line):
        return result
    elif match := re.match(f"(negative )?({'|'.join(NUMBERS)})", line):
        value = NUMBERS[match.group(2)]
        if match.group(1):
            value = -value
        return value, line[match.end():]
    else:
        return None

@instrument
def parse_expr(line: str):
    value, line = parse_value(line)
    parts = [value]

    while True:
        line = line.strip()
        if result := parse_binop(line):
            binop, line = result
            parts.append(binop)
            value, line = parse_value(line)
            parts.append(value)
        elif match := re.match(r'decremented', line):
            line = line[match.end():]
            parts.append('-')
            parts.append('1')
        else:
            break

    expr = ' '.join(map(str, parts)) if parts else 'None'
    return expr, line

@instrument
def parse_binop(line: str):
    line = line.strip()
    if match := re.match(r'plus ', line):
        return '+', line[match.end():]
    elif match := re.match(r'minus ', line):
        return '-', line[match.end():]
    elif match := re.match(r'times ', line):
        return '*', line[match.end():]
    elif match := re.match(r'modulo ', line):
        return '%', line[match.end():]
    elif match := re.match(r'(is )?less than or (equals|equal to)', line):
        return '<=', line[match.end():]
    elif match := re.match(r'(is )?(more|greater) than or (equals|equal to)', line):
        return '>=', line[match.end():]
    elif match := re.match(r'(is )?less than ', line):
        return '<', line[match.end():]
    elif match := re.match(r'(is )?(more|greater) than ', line):
        return '>', line[match.end():]
    else:
        return None

@instrument
def parse_line(line: str):
    line = line.lower().strip().replace(',', '')
    if match := re.match(r'please ', line):
        line = line[match.end():].strip()
    if match := re.match(r'define.*?function (\w+).*?(taking|takes) +([a-z0-9]+)', line):
        line = line[match.end():]
        name = match.group(1)
        n_args = parse_number(match.group(3))
        argnames = ARGNAMES[:n_args]
        return 'def', (name, argnames), line
    elif match := re.match(r'if ', line):
        line = line[match.end():]
        expr, line = parse_expr(line)
        return 'if', expr, line
    elif match := re.match(r'(otherwise|else) ', line):
        return 'else', None, line[match.end():]
    elif match := re.match(r'return ', line):
        line = line[match.end():]
        expr, line = parse_expr(line)
        return 'return', expr, line
    else:
        return None

@instrument
def parse(text: str):
    parts = []
    for line in text.splitlines():
        line_parts = []
        while line:
            result = parse_line(line.lower())
            if result:
                tag, args, line = result
                line_parts.append((tag, args))
            else:
                line = ''
        # NOTE: if line_parts is empty, that's still meaningful!..
        # When generating code, it means we should reset the indentation.
        parts.append(line_parts)
    return parts

@instrument
def gen(parts) -> str:
    global _funcname
    lines = []
    def add_line(line: str):
        if _funcname:
            line = line.replace(CUR_FUNC, _funcname)
        indent = '  ' * (depth + line_depth)
        lines.append(indent + line)
    depth = 0
    for line_parts in parts:
        if not line_parts:
            # Empty lines mean we totally reset the indentation.
            # This can be used to e.g. end a function defintion.
            depth = 0
            lines.append('')
            _funcname = None
            continue
        line_depth = 0
        for tag, args in line_parts:
            if tag == 'def':
                name, argnames = args
                add_line(f'def {name}({", ".join(argnames)}):')
                depth = 1
                _funcname = name
            elif tag == 'if':
                expr = args
                add_line(f'if {expr}:')
                line_depth += 1
            elif tag == 'else':
                add_line('else:')
                line_depth += 1
            elif tag == 'return':
                expr = args
                add_line(f'return {expr}')
            else:
                raise Exception(f"Unknown tag: {tag!r}")
    return '\n'.join(lines)


TEXT1 = """
Define a function fac which takes a number.
If the number is less than or equal to 1, return 1.
Otherwise, return the number times the function, passed the number decremented.
""".strip()

TEXT2 = """
Please define the function fib, taking two numbers.
If the first number is less than or equal to 1, return it as-is.
Otherwise, return the function passed the number minus one, plus the function passed the number minus two.
""".strip()

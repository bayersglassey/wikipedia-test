from completer import *

"""

    TODO: figure out the following:

        # This was generated with COMMAND_OR_SENTENCE.generate()
        words = 'sauce had sitted because fruit taked ( they had reached her and he pour us )'.split()

        # ...so why doesn't this find any matches??
        COMMAND_OR_SENTENCE.fullmatch(words, verbose=True)

        # I assume this is indicating that MaxRecursionNode's logic is
        # slightly different when matching vs when generating...

"""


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

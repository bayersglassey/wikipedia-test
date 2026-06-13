from completer import *

"""

    TODO:

        It's apparently possible for SENTENCE to match some words which
        contain the pair '(', ')':

            In [5]: for i in range(5):
               ...:     words = SENTENCE.generate()
               ...:     print(words)
               ...:     print(words_to_sentence(words))
               ...:     SENTENCE.pprint_matches(words, oneline=True)

            ['some', 'fruit', 'will', 'pour', '(', '<<', 'she', 'will', 'sit', 'here', '(', ')', '>>', 'eat', 'you', 'into', 'the', 'person', ')']
            Some fruit will pour ("she will sit here ()" eat you into the person).

            ...etc...

"""


VOWELS = 'aiueo'

SUBJ_PRONOUN = OneOfLiteralNode('SUBJ_PRONOUN', (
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

OBJ_PRONOUN = OneOfLiteralNode('OBJ_PRONOUN', (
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

NOUN = OneOfLiteralNode('NOUN', (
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
    'trees',
))

QUALIFIER = OneOfLiteralNode('QUALIFIER', (
    'the',
    'a',
    'no',
    'some',
    'all',
))

LOCATION = OneOfLiteralNode('LOCATION', (
    'here',
    'there',
    'nowhere',
    'everywhere',
    'somewhere',
))

COMPLEX_LOCATION = OneOfNode('COMPLEX_LOCATION')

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
    COMPLEX_NOUN,
    COMPLEX_LOCATION,
))

COMPLEX_LOCATION_CONNECTOR = OneOfLiteralNode('COMPLEX_LOCATION_CONNECTOR', (
    'to',
    'by',
    'into',
    'towards',
    'through',
    'throughout',
))

COMPLEX_LOCATION.extend(
    LOCATION,
    SeriesNode(None, (COMPLEX_LOCATION_CONNECTOR, OBJ)),
)

VERB_WORDS = (
    'is',
    'go',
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
    'leave',
    'enter',
    'walk',
    'rustle',
)

VERB = OneOfLiteralNode('VERB', VERB_WORDS)

def past_tense(verb: str) -> str:
    if verb == 'is':
        return 'was'
    elif verb == 'go':
        return 'went'
    last_letter = verb[-1]
    if last_letter in VOWELS:
        return verb + 'd'
    elif last_letter in 'tbd':
        return verb + last_letter + 'ed'
    else:
        return verb + 'ed'

PAST_VERB = OneOfLiteralNode('PAST_VERB', map(past_tense, VERB_WORDS))

def ongoing_tense(verb: str) -> str:
    if verb == 'is':
        return 'being'
    if len(verb) >= 2 and verb[-1] in VOWELS and verb[-2] not in VOWELS:
        # E.g. 'take' -> 'taking'
        verb = verb[:-1]
    elif verb[-1] in 'tbd':
        verb += verb[-1]
    return verb + 'ing'

ONGOING_VERB = OneOfLiteralNode('ONGOING_VERB', map(ongoing_tense, VERB_WORDS))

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
SVOO = SeriesNode('SVOO', (
    SUBJ,
    COMPLEX_VERB,
    OBJ,
    OBJ,
))
SV = SeriesNode('SV', (
    SUBJ,
    COMPLEX_VERB,
))
VO = SeriesNode('VO', (
    COMPLEX_VERB,
    OBJ,
))

COMPLEX_NOUN.extend(
    SeriesNode('NOUN_WITH_WHICH', (
        QUALIFIED_NOUN,
        'which',
        OneOfNode(None, (COMPLEX_VERB, VO)),
    )),
)

CONNECTOR_PUNCT = OneOfLiteralNode('CONNECTOR_PUNCT', (
    ',',
    ';',
    ':',
    '—',
))

CONNECTOR_WORD = OneOfLiteralNode('CONNECTOR_WORD', (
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
    SVOO,
    WeightedNode(SVO, 2),
    WeightedNode(SV, 2),
    MaxRecursionNode(SENTENCE, 3, CONNECTED_SENTENCE),
    MaxRecursionNode(SENTENCE_WITH_ASIDE, 1),
    SeriesNode('SENTENCE_WITH_WHICH', (
        OneOfNode(None, (SVO, VO)),
        'which',
        OneOfNode(None, (COMPLEX_VERB, VO)),
    )),
)

IMPERATIVE = SeriesNode('IMPERATIVE', (VERB, OBJ))

COMMAND = OneOfNode('COMMAND')

COMMAND_CONNECTOR_WORD = OneOfLiteralNode('COMMAND_CONNECTOR_WORD', (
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

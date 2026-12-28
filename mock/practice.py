"""Practice mode: written questions and plain checks. It never calls the AI, so it needs no key."""

import random
import re

# question, what a strong answer covers, an example of part of one
OPENERS = [
    ('Tell me about yourself, and why you want this kind of work.',
     'Who you are now, one thing you have done that fits, and why this job is the next step.',
     'I’m in my second year of computer science. Last term I built a stock app for my uncle’s shop, and he still '
     'uses it. Seeing someone rely on my work is why I want to do this every day.'),
    ('What have you taught yourself recently, and how did you go about it?',
     'What you learned, the steps you took, and something you made with it.',
     'I wanted to learn Docker, so I moved one of my own projects into it over a weekend. It broke four times. '
     'Now anyone in my team can start that project with one command.'),
]
STORIES = [
    ('Tell me about a project you’re proud of. What was your part in it?',
     'What it does, the piece you did yourself, and what happened when people used it.',
     'I wrote the booking screen. The first version let two people take the same seat, so I added a check on the '
     'server. After that we ran 200 test bookings without a clash.'),
    ('Tell me about a time a project went wrong.',
     'What went wrong, what you did about it, and what you do differently now.',
     'Two days before the deadline our database got corrupted. I restored most of it from Git and we retyped the '
     'rest. We handed it in on time, and now I back up every evening.'),
    ('Tell me about a time you disagreed with someone in your team.',
     'Both sides of the disagreement, how you settled it, and how it turned out.',
     'He wanted to rewrite the page and I wanted to fix it. I suggested we each try for an hour. His version was '
     'shorter, so we used his, and I wrote the tests.'),
    ('Tell me about a bug that took you a long time to find.',
     'What you saw, how you narrowed it down, and the cause.',
     'Orders vanished about once a day. I logged every step and saw it only happened after midnight. We were saving '
     'the time in one zone and reading it in another.'),
    ('Tell me about a time you had two deadlines at once.',
     'How you chose what came first, who you told, and the result.',
     'I had an exam and a client demo on the same Friday. I asked the client on Monday if we could cut one screen. '
     'They agreed, I finished the demo on Wednesday, and I passed the exam.'),
    ('Tell me about feedback that was hard to hear.',
     'What they said, what you changed, and how you know it helped.',
     'My tutor said nobody could follow my code. I started writing the function names first and asked a friend to '
     'read each one. In the next review I got two comments instead of thirty.'),
    ('Explain something technical from your work to someone who has never written code.',
     'One idea, a comparison from everyday life, and why it matters to them.',
     'A cache is like keeping the salt on the table instead of in the cupboard. You use it all the time, so you '
     'keep it close. It made our page open in one second instead of four.'),
    ('Tell me about a time you helped someone else do their work.',
     'What they were stuck on, what you did, and what they could do afterwards.',
     'A classmate kept losing work in Git. I drew the branches on paper and we fixed one conflict together. The '
     'next week she fixed one for somebody else.'),
]
EXAMPLES = {question: example for question, _, example in OPENERS + STORIES}

ACTIONS = (
    r'\bI (?:also |then |first |finally |quickly )?(?!was\b|am\b|had\b|think\b|like\b|want\b|feel\b|need(?:ed)?\b|want(?:ed)?\b)'
    r'(?:\w{2,}ed|built|wrote|made|led|took|found|ran|split|taught|chose|drew|read|set|put|gave|went|kept|told|got|did|began|spoke)\b'
)
RESULTS = (
    r'\b(?:so now|now (?:I|we|it|they|he|she|the)|as a result|in the end|after that|since then|which meant|finished|passed|'
    r'reduced|cut|saved|improved|increased|won|launched|released|delivered|handed (?:it|them) in|on time|'
    r'I learned|I learnt|it work(?:ed|s)|still us(?:es?|ing)|faster|fewer)\b'
)
SPECIFICS = r'\b\d[\d,.]*%?|(?<=[a-z,;] )[A-Z][A-Za-z+#.]+\b'
NUMBER_WORDS = r'\b(?:two|three|four|five|six|seven|eight|nine|ten|twenty|thirty|fifty|hundred|thousand|twice|half)\b'
SHORT, LONG = 60, 260


def plan_questions(length, avoid=()):
    """An easy one first, then stories. Questions they have already had come last."""
    def pick(pool, count):
        pool = random.sample(pool, len(pool))
        return sorted(pool, key=lambda item: item[0] in avoid)[:count]

    return pick(OPENERS, 1) + pick(STORIES, length - 1)


def _specific(text):
    words = [w.strip('.,') for w in re.findall(SPECIFICS, text)]
    words = [w for w in words if w and w not in ('I', 'I’m', 'I’d')]
    return words[0] if words else (re.findall(NUMBER_WORDS, text, re.I) or [''])[0]


def give_feedback(answer):
    text = answer.text.replace("'", '’')
    words = len(re.findall(r'[\w’]+', text))
    sentences = [s for s in re.split(r'[.!?\n]+', text) if s.strip()]
    specific = _specific(text)
    action = re.search(ACTIONS, text, re.I)
    result = re.search(RESULTS, text, re.I)
    checks = [
        [f'Between {SHORT} and {LONG} words', SHORT <= words <= LONG],
        ['Says what you did yourself', bool(action)],
        ['Names something exact', bool(specific)],
        ['Tells how it turned out', bool(result)],
        ['Sentences short enough to say aloud', words / max(len(sentences), 1) <= 25],
    ]
    fits, did, exact, ended, short = [ok for _, ok in checks]

    if words < 15:
        strength = 'You made a start. A sentence or two is hard to judge, so say more next time.'
    elif exact:
        strength = f'You name something exact, “{specific}”. Details like that are what people remember.'
    elif did:
        strength = f'You say what you did yourself: “{action.group(0)}”.'
    elif ended:
        strength = 'You tell them how it turned out, which many people forget.'
    elif fits:
        strength = 'It’s a good length. There’s room to follow it without losing the thread.'
    else:
        strength = 'You answered instead of skipping, and that’s the hardest part of practising.'

    if words < SHORT:
        improve = f'Say more. That was {words} words, and most good answers take about a minute, or 130 words.'
    elif not did:
        improve = 'Say what you did yourself. Start a sentence with “I built”, “I asked” or “I fixed”.'
    elif not ended:
        improve = 'Finish with the result. What changed because of what you did?'
    elif not exact:
        improve = 'Add one exact detail, such as a number, a name or a tool.'
    elif words > LONG:
        improve = f'Cut it down. That was {words} words. Keep the problem, what you did and the result.'
    elif not short:
        improve = 'Break up the long sentences. If you need a second breath, make it two.'
    else:
        improve = 'Say it aloud once and time it. If it’s under two minutes, it’s ready.'

    return {'checks': checks, 'strength': strength, 'improve': improve, 'stronger': EXAMPLES.get(answer.question, '')}

from unittest import TestCase

from .speech_metrics import (
    average_sentence_length,
    filler_rate,
    filler_words,
    sentence_count,
    topic_coverage,
    vocabulary_variety,
    word_count,
    words_per_minute,
)


class SpeechMetricsTests(TestCase):
    def test_words_keep_contractions_and_unicode_letters(self):
        self.assertEqual(word_count("Café DON'T re-run; 2… हिंदी."), 6)
        self.assertEqual(word_count('I’m ready and you’re ready.'), 5)

    def test_pace_uses_speaking_time_before_elapsed_time(self):
        text = 'I like to solve practical problems.'
        self.assertEqual(words_per_minute(text, speaking_seconds=3, duration_seconds=12), 120.0)
        self.assertEqual(words_per_minute(text, duration_seconds=12), 30.0)
        self.assertIsNone(words_per_minute(text))
        self.assertIsNone(words_per_minute(text, speaking_seconds=0, duration_seconds=12))
        self.assertIsNone(words_per_minute(text, duration_seconds=-1))
        self.assertIsNone(words_per_minute(text, duration_seconds=float('nan')))
        self.assertIsNone(words_per_minute(text, speaking_seconds=float('inf')))

    def test_all_configured_fillers_are_recognised_in_order(self):
        text = 'Um, uh, er, ah, like, you know, I mean, basically, actually, sort of, kind of, so.'
        self.assertEqual(filler_words(text), [
            'um', 'uh', 'er', 'ah', 'like', 'you know', 'i mean',
            'basically', 'actually', 'sort of', 'kind of', 'so',
        ])

    def test_like_needs_pauses_and_fillers_are_whole_words(self):
        self.assertEqual(filler_words('Like, it is, like, snowing.'), ['like', 'like'])
        self.assertEqual(filler_words('I like, for example, art. It looks like snow.'), [])
        self.assertEqual(filler_words('I would like to buy a drum and some software.'), [])

    def test_filler_phrases_count_once_in_the_rate(self):
        self.assertEqual(filler_words('Um, you know, um.'), ['um', 'you know', 'um'])
        self.assertEqual(filler_rate('Um, you know, I try new ideas daily.'), 25.0)

    def test_sentence_count_and_average_include_a_trailing_fragment(self):
        text = 'One two?! ...Three four.\nFive six'
        self.assertEqual(sentence_count(text), 3)
        self.assertEqual(average_sentence_length(text), 2.0)
        self.assertEqual(sentence_count('I used 3.5 units.'), 1)
        self.assertEqual(sentence_count('One line\nAnother line'), 2)

    def test_vocabulary_variety_is_case_insensitive(self):
        self.assertEqual(vocabulary_variety('I test code, and I test again again.'), 0.625)
        self.assertEqual(vocabulary_variety("Don't don’t café CAFE\u0301"), 0.5)

    def test_coverage_preserves_labels_and_matches_whole_keywords(self):
        text = 'We set goals for our career. One box held the team’s skills. We used PostgreSQL and APIs.'
        topics = ['Career goals', 'boxes', 'Team skill', 'API', 'SQL', 'improvement plan']
        self.assertEqual(topic_coverage(text, topics), {
            'covered_topics': ['Career goals', 'boxes', 'Team skill', 'API'],
            'missing_topics': ['SQL', 'improvement plan'],
        })
        self.assertEqual(topic_coverage('A clear example', ['clear plan', 'clear example']), {
            'covered_topics': ['clear example'], 'missing_topics': ['clear plan'],
        })

    def test_empty_and_punctuation_only_answers(self):
        for text in ('', '  ', '… ?!'):
            with self.subTest(text=text):
                self.assertEqual(word_count(text), 0)
                self.assertEqual(words_per_minute(text, duration_seconds=60), 0.0)
                self.assertEqual(filler_words(text), [])
                self.assertEqual(filler_rate(text), 0.0)
                self.assertEqual(sentence_count(text), 0)
                self.assertEqual(average_sentence_length(text), 0.0)
                self.assertEqual(vocabulary_variety(text), 0.0)
                self.assertEqual(topic_coverage(text, ['teamwork', '...']), {
                    'covered_topics': [], 'missing_topics': ['teamwork', '...'],
                })
        self.assertEqual(topic_coverage('Some answer', []), {'covered_topics': [], 'missing_topics': []})

    def test_metrics_on_a_long_answer(self):
        text = 'Um, reliable work matters. ' * 20_000
        self.assertEqual(word_count(text), 80_000)
        self.assertEqual(words_per_minute(text, duration_seconds=60), 80_000.0)
        self.assertEqual(filler_rate(text), 25.0)
        self.assertEqual(sentence_count(text), 20_000)
        self.assertEqual(average_sentence_length(text), 4.0)
        self.assertEqual(vocabulary_variety(text), 0.00005)
        self.assertEqual(topic_coverage(text, ['reliable work', 'teamwork']), {
            'covered_topics': ['reliable work'], 'missing_topics': ['teamwork'],
        })

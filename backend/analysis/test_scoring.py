from dataclasses import replace
from unittest import TestCase

from .scoring import QuestionScoreInput, _rating, score_interview
from .scoring_config import SCORE_VERSION

ANSWER = 'Queues keep our tasks ready. ' * 12
FULL_SIGNALS = QuestionScoreInput(
    1, 'answered', text=ANSWER, duration_seconds=60, first_word_delay_seconds=9,
    speaking_seconds=30, recognition_confidence=0.8, expected_topics=('queues', 'thread safety'),
    evaluation={
        'ai_used': True, 'relevance': 90, 'accuracy': 80, 'completeness': 70,
        'clarity': 80, 'grammar_score': 90,
        'covered_topics': ['queues', 'thread safety'], 'missing_topics': [],
    },
    face_metrics={'frames_analysed': 200, 'face_visible_percent': 95, 'eye_contact_percent': 80, 'engagement_score': 70},
)


class ScoringTests(TestCase):
    def test_exact_scores_with_all_signals(self):
        result = score_interview([FULL_SIGNALS], 120)
        self.assertEqual(
            {name: category['score'] for name, category in result['categories'].items()},
            {'communication': 94.5, 'confidence': 74.0, 'technical_relevance': 68.0, 'professionalism': 79.0},
        )
        self.assertEqual(result['overall_score'], 79.1)
        self.assertEqual(result['rating'], 'Good')
        self.assertEqual(result['score_version'], SCORE_VERSION)
        self.assertTrue(result['ai_used'])
        self.assertTrue(result['vision_used'])
        self.assertEqual(result['omitted_categories'], [])

        question = result['questions'][0]
        self.assertEqual(question['metrics']['covered_topics'], ['queues'])
        self.assertEqual(question['metrics']['missing_topics'], ['thread safety'])
        self.assertEqual(question['sub_scores']['communication']['pace']['inputs']['words_per_minute'], 120.0)
        self.assertEqual(question['sub_scores']['confidence']['speaking_continuity']['inputs']['speaking_share'], 0.5)
        self.assertEqual(question['sub_scores']['professionalism']['time_management']['inputs']['time_left_seconds'], 60)
        for category in question['sub_scores'].values():
            for sub_score in category.values():
                self.assertTrue(sub_score['explanation'].endswith('.'))
                self.assertTrue(sub_score['inputs'])

    def test_missing_signals_reweight_category_and_overall(self):
        typed = QuestionScoreInput(1, 'answered', text=ANSWER, duration_seconds=30, expected_topics=('queues',))
        result = score_interview([typed], 120)
        categories = result['categories']
        self.assertEqual(categories['communication']['score'], 100.0)
        self.assertEqual(categories['communication']['omitted_signals'], ['clarity', 'grammar'])
        self.assertEqual(categories['communication']['sub_scores']['answer_length']['effective_weight'], 15 / 65 * 100)
        self.assertIsNone(categories['confidence']['score'])
        self.assertEqual(categories['confidence']['effective_weight'], 0)
        self.assertEqual(categories['technical_relevance']['score'], 100.0)
        self.assertEqual(categories['professionalism']['score'], 92.5)
        self.assertEqual(categories['communication']['effective_weight'], 40.0)
        self.assertEqual(result['omitted_categories'], ['confidence'])
        self.assertEqual(result['overall_score'], 98.5)
        self.assertEqual(result['rating'], 'Excellent')
        self.assertFalse(result['ai_used'])
        self.assertFalse(result['vision_used'])
        relevance = result['questions'][0]['sub_scores']['technical_relevance']['question_relevance']
        self.assertEqual(relevance['inputs']['effective_weights'], {'ai_judgment': 0, 'topic_coverage': 100.0})

    def test_pace_band_penalty_and_minimum(self):
        for words, expected in ((100, 80), (110, 100), (160, 100), (170, 80), (220, 0)):
            with self.subTest(words=words):
                question = QuestionScoreInput(1, 'answered', text='word ' * words, speaking_seconds=60)
                scores = score_interview([question], 120)['questions'][0]['sub_scores']['communication']
                self.assertEqual(scores['pace']['score'], expected)

    def test_fillers_answer_length_and_language_penalties(self):
        text = 'Um, uh, we checked the queues and tasks twice daily.'
        question = QuestionScoreInput(1, 'answered', text=text)
        signals = score_interview([question], 120)['questions'][0]['sub_scores']
        self.assertEqual(signals['communication']['fillers']['score'], 0)
        self.assertEqual(signals['communication']['fillers']['inputs']['fillers_per_100_words'], 20.0)

        text = 'Um, bruh, bruh, gonna. ' + 'work ' * 16
        question = replace(question, text=text)
        signals = score_interview([question], 120)['questions'][0]['sub_scores']
        self.assertEqual(signals['communication']['fillers']['score'], 50)
        self.assertEqual(signals['communication']['answer_length']['score'], 20 / 60 * 100)
        self.assertEqual(signals['professionalism']['professional_language']['score'], 40)
        self.assertEqual(signals['professionalism']['professional_language']['inputs']['flagged_word_count'], 3)

    def test_hesitation_and_speaking_continuity_thresholds(self):
        for delay, speaking, hesitation, continuity in (
            (0, 0, 100, 0), (3, 15, 100, 50), (9, 30, 50, 100), (15, 40, 0, 100), (18, 45, 0, 100),
        ):
            with self.subTest(delay=delay, speaking=speaking):
                question = replace(FULL_SIGNALS, first_word_delay_seconds=delay, speaking_seconds=speaking)
                signals = score_interview([question], 120)['questions'][0]['sub_scores']['confidence']
                self.assertEqual(signals['hesitation']['score'], hesitation)
                self.assertEqual(signals['speaking_continuity']['score'], continuity)

    def test_camera_missing_uses_measured_hesitation_and_continuity(self):
        question = replace(FULL_SIGNALS, face_metrics={})
        result = score_interview([question], 120)
        confidence = result['categories']['confidence']
        self.assertEqual(confidence['score'], 4000 / 55)
        self.assertEqual(confidence['omitted_signals'], ['eye_contact', 'facial_engagement'])
        self.assertFalse(result['vision_used'])

    def test_zeros_are_valid_camera_and_recogniser_signals(self):
        question = replace(FULL_SIGNALS, recognition_confidence=0, face_metrics={
            'frames_analysed': 60, 'face_visible_percent': 0, 'eye_contact_percent': 0, 'engagement_score': 0,
        })
        result = score_interview([question], 120)
        self.assertTrue(result['vision_used'])
        self.assertEqual(result['categories']['confidence']['omitted_signals'], [])
        self.assertEqual(result['categories']['confidence']['score'], 40.0)
        self.assertEqual(result['categories']['communication']['sub_scores']['clarity']['score'], 0.0)

    def test_scored_subsignal_averages_available_questions(self):
        first = replace(FULL_SIGNALS, recognition_confidence=0.5)
        second = replace(FULL_SIGNALS, question_id=2, recognition_confidence=None)
        third = replace(FULL_SIGNALS, question_id=3, recognition_confidence=0.9)
        result = score_interview([first, second, third], 120)
        clarity = result['categories']['communication']['sub_scores']['clarity']
        self.assertEqual(clarity['score'], 70.0)
        self.assertEqual(clarity['inputs']['question_scores'], [{'question_id': 1, 'score': 50}, {'question_id': 3, 'score': 90}])
        self.assertEqual(clarity['inputs']['missing_question_ids'], [2])
        self.assertEqual(result['questions'][1]['omitted_signals']['communication'], ['clarity'])

    def test_technical_and_etiquette_include_unanswered_questions(self):
        answered = QuestionScoreInput(1, 'answered', text=ANSWER, duration_seconds=30, expected_topics=('queues',))
        result = score_interview([
            answered, QuestionScoreInput(2, 'skipped'), QuestionScoreInput(3, 'expired'), QuestionScoreInput(4, 'pending'),
        ], 120)
        categories = result['categories']
        self.assertEqual(categories['technical_relevance']['score'], 25.0)
        self.assertEqual(categories['professionalism']['sub_scores']['time_management']['score'], 18.75)
        self.assertEqual(categories['professionalism']['sub_scores']['etiquette']['score'], 25.0)
        self.assertEqual(categories['professionalism']['score'], 60.625)

    def test_professionalism_uses_time_left_and_both_organisation_cutoffs(self):
        for duration, sentences, words, time_score, organisation in (
            (30, 2, 40, 75, 100), (119, 2, 39, 1 / 120 * 100, 0), (125, 1, 40, 0, 0),
        ):
            with self.subTest(duration=duration, sentences=sentences, words=words):
                text = 'word. ' * (sentences - 1) + 'word ' * (words - sentences + 1)
                question = QuestionScoreInput(1, 'answered', text=text, duration_seconds=duration)
                scores = score_interview([question], 120)['questions'][0]['sub_scores']['professionalism']
                self.assertEqual(scores['time_management']['score'], time_score)
                self.assertEqual(scores['response_organisation']['score'], organisation)
        ai = score_interview([FULL_SIGNALS], 120)['questions'][0]['sub_scores']['professionalism']
        self.assertEqual(ai['response_organisation']['score'], 80)

    def test_audio_without_text_uses_timing_where_available(self):
        audio = QuestionScoreInput(1, 'answered', duration_seconds=60, expected_topics=('queues',))
        result = score_interview([audio], 120)
        self.assertEqual(result['omitted_categories'], ['communication', 'confidence', 'technical_relevance'])
        self.assertEqual(result['categories']['professionalism']['score'], 70.0)
        self.assertEqual(result['overall_score'], 70.0)

    def test_all_skipped_is_zero_and_poor(self):
        result = score_interview([QuestionScoreInput(1, 'skipped'), QuestionScoreInput(2, 'skipped')], 120)
        self.assertEqual(result['overall_score'], 0.0)
        self.assertEqual(result['rating'], 'Poor')
        self.assertEqual(result['omitted_categories'], ['communication', 'confidence'])
        self.assertIsNone(result['categories']['communication']['score'])
        self.assertIsNone(result['categories']['confidence']['score'])
        self.assertEqual(result['categories']['technical_relevance']['score'], 0.0)
        self.assertEqual(result['categories']['professionalism']['score'], 0.0)

    def test_rating_bands_use_rounded_overall_score(self):
        for overall, rating in (
            (100, 'Excellent'), (90, 'Excellent'), (89.9, 'Good'), (75, 'Good'),
            (74.9, 'Average'), (60, 'Average'), (59.9, 'Needs improvement'),
            (40, 'Needs improvement'), (39.9, 'Poor'), (0, 'Poor'),
        ):
            with self.subTest(overall=overall):
                self.assertEqual(_rating(overall), rating)
        for judgment, overall, rating in ((84.9, 89.9, 'Good'), (84.94, 90.0, 'Excellent')):
            with self.subTest(judgment=judgment):
                question = QuestionScoreInput(1, 'answered', evaluation={
                    'ai_used': True, 'relevance': judgment, 'accuracy': judgment, 'completeness': judgment,
                })
                result = score_interview([question], 120)
                self.assertEqual(result['overall_score'], overall)
                self.assertEqual(result['rating'], rating)

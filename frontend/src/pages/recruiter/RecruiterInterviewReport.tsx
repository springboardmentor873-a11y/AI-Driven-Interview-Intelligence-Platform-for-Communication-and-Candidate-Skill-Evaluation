
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
    ArrowLeft,
    User,
    Mail,
    Calendar,
    Award,
    MessageSquare,
    Brain,
    BriefcaseBusiness,
    ShieldCheck,
    CheckCircle,
    AlertCircle,
    Lightbulb,
    Loader2,
    Download,
} from "lucide-react";

import jsPDF from "jspdf";
import autoTable from "jspdf-autotable";

import {
    getCandidateInterviewReport,
    type RecruiterInterviewSessionResponse,
} from "../../api/interview";

const RecruiterInterviewReport = () => {
    const { sessionId } = useParams<{ sessionId: string }>();
    const navigate = useNavigate();

    const [session, setSession] =
        useState<RecruiterInterviewSessionResponse | null>(null);

    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        const fetchReport = async () => {
            try {
                setLoading(true);
                setError("");

                if (!sessionId || isNaN(Number(sessionId))) {
                    throw new Error("Invalid interview session ID.");
                }

                const data = await getCandidateInterviewReport(
                    Number(sessionId)
                );

                setSession(data);
            } catch (err) {
                console.error("Failed to load interview report:", err);

                setError(
                    err instanceof Error
                        ? err.message
                        : "Unable to load interview report."
                );
            } finally {
                setLoading(false);
            }
        };

        fetchReport();
    }, [sessionId]);

    if (loading) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gray-50">
                <div className="text-center">
                    <Loader2 className="w-10 h-10 animate-spin text-teal-600 mx-auto mb-3" />
                    <p className="text-gray-600">
                        Loading interview report...
                    </p>
                </div>
            </div>
        );
    }

    if (error || !session || !session.evaluation) {
        return (
            <div className="min-h-screen bg-gray-50 flex items-center justify-center p-6">
                <div className="bg-white rounded-xl shadow-sm p-8 max-w-md w-full text-center">
                    <AlertCircle className="w-12 h-12 text-red-500 mx-auto mb-4" />

                    <h2 className="text-xl font-bold text-gray-800 mb-2">
                        Report Unavailable
                    </h2>

                    <p className="text-gray-600 mb-6">
                        {error || "The interview report could not be loaded."}
                    </p>

                    <button
                        onClick={() => navigate("/recruiter/dashboard")}
                        className="px-5 py-2.5 bg-teal-700 text-white rounded-lg hover:bg-teal-800"
                    >
                        Back to Dashboard
                    </button>
                </div>
            </div>
        );
    }



    const handleDownloadPDF = () => {
        if (!session || !session.evaluation) return;

        const doc = new jsPDF();
        const evaluation = session.evaluation;

        const pageWidth = doc.internal.pageSize.getWidth();
        const pageHeight = doc.internal.pageSize.getHeight();
        const margin = 14;
        const contentWidth = pageWidth - margin * 2;

        // Report heading
        doc.setFont("helvetica", "bold");
        doc.setFontSize(20);
        doc.text("SmartHire AI", margin, 18);

        doc.setFontSize(15);
        doc.text("Interview Performance Report", margin, 29);

        doc.setFont("helvetica", "normal");
        doc.setFontSize(10);
        doc.text(`Session ID: #${session.id}`, margin, 38);
        doc.text(
            `Generated: ${new Date().toLocaleDateString("en-IN")}`,
            margin,
            44
        );

        // Candidate information
        autoTable(doc, {
            startY: 52,
            head: [["Candidate Information", "Details"]],
            body: [
                ["Candidate Name", session.candidate_name],
                ["Email", session.candidate_email],
                [
                    "Interview Date",
                    new Date(session.started_at).toLocaleDateString("en-IN"),
                ],
                ["Interview Type", session.interview_type],
                ["Difficulty", session.difficulty],
                ["Status", session.status],
                ["Total Questions", String(session.questions?.length ?? 0)],
            ],
            theme: "grid",
            headStyles: { fillColor: [15, 118, 110] },
            margin: { left: margin, right: margin },
        });

        // Overall score
        autoTable(doc, {
            startY: (doc as any).lastAutoTable.finalY + 8,
            head: [["Overall Performance", "Score"]],
            body: [
                ["Overall Score", `${evaluation.overall_score}%`],
                ["Rating", evaluation.rating],
            ],
            theme: "grid",
            headStyles: { fillColor: [15, 118, 110] },
            margin: { left: margin, right: margin },
        });

        // Category scores
        autoTable(doc, {
            startY: (doc as any).lastAutoTable.finalY + 8,
            head: [["Performance Category", "Score"]],
            body: [
                ["Communication", `${evaluation.category_scores.communication}%`],
                [
                    "Confidence",
                    evaluation.category_scores.confidence === null
                        ? "N/A"
                        : `${evaluation.category_scores.confidence}%`,
                ],
                [
                    "Technical Relevance",
                    `${evaluation.category_scores.technical_relevance}%`,
                ],
                ["Professionalism", `${evaluation.category_scores.professionalism}%`],
            ],
            theme: "grid",
            headStyles: { fillColor: [15, 118, 110] },
            margin: { left: margin, right: margin },
        });

        // Skill-wise scores
        const skillRows = Object.entries(
            evaluation.skill_wise_scores || {}
        ).map(([skill, data]) => [
            skill,
            `${data.score}%`,
            String(data.total_questions),
            data.rating,
        ]);

        if (skillRows.length > 0) {
            autoTable(doc, {
                startY: (doc as any).lastAutoTable.finalY + 8,
                head: [["Skill", "Score", "Questions", "Rating"]],
                body: skillRows,
                theme: "grid",
                headStyles: { fillColor: [15, 118, 110] },
                margin: { left: margin, right: margin },
            });
        }


        // Dynamic content flow
        let y = (doc as any).lastAutoTable.finalY + 12;

        const bottomMargin = 18;
        const lineHeight = 5;

        const checkPageSpace = (requiredHeight: number) => {
            if (y + requiredHeight > pageHeight - bottomMargin) {
                doc.addPage();
                y = 20;
            }
        };

        // Add paragraph without separating its label from its first line
        const addParagraph = (label: string, value: string) => {
            doc.setFont("helvetica", "normal");
            doc.setFontSize(9);

            const lines = doc.splitTextToSize(
                value || "Not available.",
                contentWidth
            );

            // Keep label and at least the first content line together
            checkPageSpace(11);

            doc.setFont("helvetica", "bold");
            doc.setFontSize(10);
            doc.text(label, margin, y);
            y += 5;

            doc.setFont("helvetica", "normal");
            doc.setFontSize(9);

            lines.forEach((line: string) => {
                checkPageSpace(lineHeight);
                doc.text(line, margin, y);
                y += lineHeight;
            });

            y += 3;
        };

        const addHeading = (heading: string, reserveHeight = 20) => {
            checkPageSpace(reserveHeight);

            doc.setFont("helvetica", "bold");
            doc.setFontSize(13);
            doc.text(heading, margin, y);

            y += 9;
        };

        const addList = (heading: string, items: string[]) => {
            // Reserve space so heading and first item stay together
            addHeading(heading, 30);

            if (!items || items.length === 0) {
                addParagraph("Information", "No information available.");
                return;
            }

            items.forEach((item, index) => {
                addParagraph(`${index + 1}.`, item);
            });

            y += 3;
        };

        // Strengths, improvements and recommendations
        addList("Candidate Strengths", evaluation.overall_strengths);
        addList("Areas to Improve", evaluation.areas_to_improve);
        addList("AI Recommendations", evaluation.recommendations);

        // Question-wise evaluation
        addHeading("Question-wise Evaluation", 25);

        evaluation.question_evaluations.forEach((item) => {
            const question = session.questions?.find(
                (q) => q.question_number === item.question_number
            );

            const answer = session.answers?.find(
                (a) => a.question_number === item.question_number
            );

            // Keep question heading and its first section together
            checkPageSpace(50);

            doc.setFont("helvetica", "bold");
            doc.setFontSize(11);
            doc.text(`Question ${item.question_number}`, margin, y);

            y += 7;

            addParagraph(
                "Question",
                question?.question || "Question unavailable."
            );

            addParagraph("Skill", item.skill || "General");

            addParagraph("Score", `${item.score}%`);

            addParagraph(
                "Candidate Answer",
                answer?.answer || "No answer recorded."
            );

            addParagraph(
                "Strengths",
                item.strengths?.length
                    ? item.strengths.map((point) => `- ${point}`).join("\n")
                    : "None available."
            );

            addParagraph(
                "Missing Points",
                item.missing_points?.length
                    ? item.missing_points.map((point) => `- ${point}`).join("\n")
                    : "None."
            );

            addParagraph(
                "AI Feedback",
                item.feedback || "Not available."
            );

            addParagraph(
                "Suggested Improved Answer",
                item.improved_answer || "Not available."
            );

            y += 5;
        });


        // Footer and page numbers
        const pageCount = doc.getNumberOfPages();

        for (let i = 1; i <= pageCount; i++) {
            doc.setPage(i);

            doc.setFont("helvetica", "normal");
            doc.setFontSize(8);

            doc.text(
                `SmartHire AI | Session #${session.id} | Page ${i} of ${pageCount}`,
                margin,
                pageHeight - 8
            );
        }

        doc.save(
            `SmartHire_Interview_Report_Session_${session.id}.pdf`
        );
    };



    const evaluation = session.evaluation;
    const categoryScores = evaluation.category_scores;

    const scoreCards = [
        {
            title: "Communication",
            score: categoryScores.communication,
            icon: MessageSquare,
            color: "blue",
        },
        {
            title: "Confidence",
            score: categoryScores.confidence,
            icon: ShieldCheck,
            color: "purple",
        },
        {
            title: "Technical Relevance",
            score: categoryScores.technical_relevance,
            icon: Brain,
            color: "teal",
        },
        {
            title: "Professionalism",
            score: categoryScores.professionalism,
            icon: BriefcaseBusiness,
            color: "orange",
        },
    ];

    const formatDate = (date: string) => {
        return new Date(date).toLocaleDateString("en-IN", {
            day: "numeric",
            month: "long",
            year: "numeric",
        });
    };

    return (
        <div className="min-h-screen bg-gray-50">
            {/* Header */}
            <header className="bg-white border-b border-gray-200">
                <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-5">
                    <button
                        onClick={() => navigate("/recruiter/dashboard")}
                        className="flex items-center gap-2 text-gray-600 hover:text-teal-700 mb-4"
                    >
                        <ArrowLeft size={18} />
                        Back to Recruiter Dashboard
                    </button>

                    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                        <div>
                            <h1 className="text-2xl font-bold text-gray-900">
                                Interview Performance Report
                            </h1>

                            <p className="text-gray-500 mt-1">
                                Detailed AI-powered candidate evaluation
                            </p>
                        </div>

                        <div className="flex flex-wrap items-center gap-3">
                            <button
                                onClick={handleDownloadPDF}
                                className="flex items-center gap-2 px-4 py-2 bg-teal-700 text-white rounded-lg hover:bg-teal-800 transition-colors"
                            >
                                <Download size={18} />
                                Download PDF
                            </button>

                            <span className="px-4 py-2 bg-green-100 text-green-700 rounded-full text-sm font-semibold">
                                Completed Interview
                            </span>
                        </div>
                    </div>
                </div>
            </header>

            <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
                {/* Candidate Information */}
                <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                    <h2 className="text-lg font-bold text-gray-800 mb-5">
                        Candidate Information
                    </h2>

                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                        <div className="flex items-center gap-3">
                            <div className="p-3 bg-teal-50 rounded-lg">
                                <User className="text-teal-700" />
                            </div>

                            <div>
                                <p className="text-sm text-gray-500">Candidate</p>
                                <p className="font-semibold text-gray-800">
                                    {session.candidate_name}
                                </p>
                            </div>
                        </div>

                        <div className="flex items-center gap-3">
                            <div className="p-3 bg-blue-50 rounded-lg">
                                <Mail className="text-blue-700" />
                            </div>

                            <div>
                                <p className="text-sm text-gray-500">Email</p>
                                <p className="font-semibold text-gray-800 break-all">
                                    {session.candidate_email}
                                </p>
                            </div>
                        </div>

                        <div className="flex items-center gap-3">
                            <div className="p-3 bg-purple-50 rounded-lg">
                                <Calendar className="text-purple-700" />
                            </div>

                            <div>
                                <p className="text-sm text-gray-500">Interview Date</p>
                                <p className="font-semibold text-gray-800">
                                    {formatDate(session.started_at)}
                                </p>
                            </div>
                        </div>

                        <div className="flex items-center gap-3">
                            <div className="p-3 bg-orange-50 rounded-lg">
                                <Award className="text-orange-700" />
                            </div>

                            <div>
                                <p className="text-sm text-gray-500">Interview Type</p>
                                <p className="font-semibold text-gray-800 capitalize">
                                    {session.interview_type}
                                </p>
                            </div>
                        </div>
                    </div>

                    <div className="flex flex-wrap gap-3 mt-6 pt-5 border-t border-gray-100">
                        <span className="px-3 py-1.5 bg-gray-100 text-gray-700 rounded-lg text-sm">
                            Difficulty: <strong className="capitalize">{session.difficulty}</strong>
                        </span>

                        <span className="px-3 py-1.5 bg-gray-100 text-gray-700 rounded-lg text-sm">
                            Session ID: <strong>#{session.id}</strong>
                        </span>

                        <span className="px-3 py-1.5 bg-gray-100 text-gray-700 rounded-lg text-sm">
                            Questions: <strong>{session.questions?.length ?? 0}</strong>
                        </span>
                    </div>
                </section>

                {/* Overall Score */}
                <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                    <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6">
                        <div>
                            <h2 className="text-lg font-bold text-gray-800">
                                Overall Interview Performance
                            </h2>

                            <p className="text-gray-500 text-sm mt-1">
                                Overall score based on AI evaluation
                            </p>

                            <p className="text-3xl font-bold text-teal-700 mt-4">
                                {evaluation.overall_score}%
                            </p>

                            <span className="inline-block mt-2 px-3 py-1 bg-teal-50 text-teal-700 rounded-full text-sm font-semibold">
                                {evaluation.rating}
                            </span>
                        </div>

                        <div className="w-full md:max-w-md">
                            <div className="flex justify-between text-sm mb-2">
                                <span className="text-gray-600">
                                    Overall Score
                                </span>

                                <strong className="text-gray-800">
                                    {evaluation.overall_score}%
                                </strong>
                            </div>

                            <div className="w-full bg-gray-200 rounded-full h-4">
                                <div
                                    className="bg-teal-600 h-4 rounded-full transition-all"
                                    style={{
                                        width: `${Math.min(
                                            100,
                                            Math.max(0, evaluation.overall_score)
                                        )}%`,
                                    }}
                                />
                            </div>
                        </div>
                    </div>
                </section>

                {/* Category Scores */}
                <section>
                    <h2 className="text-lg font-bold text-gray-800 mb-4">
                        Performance Breakdown
                    </h2>

                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
                        {scoreCards.map((item) => {
                            const Icon = item.icon;

                            return (
                                <div
                                    key={item.title}
                                    className="bg-white rounded-xl shadow-sm border border-gray-100 p-5"
                                >
                                    <div className="flex items-center justify-between mb-4">
                                        <div className="p-3 bg-gray-100 rounded-lg">
                                            <Icon className="text-gray-700" size={22} />
                                        </div>

                                        <span className="text-2xl font-bold text-gray-800">
                                            {item.score === null
                                                ? "N/A"
                                                : `${item.score}%`}
                                        </span>
                                    </div>

                                    <h3 className="font-semibold text-gray-800">
                                        {item.title}
                                    </h3>

                                    <div className="w-full bg-gray-200 rounded-full h-2 mt-3">
                                        <div
                                            className="bg-teal-600 h-2 rounded-full"
                                            style={{
                                                width:
                                                    item.score === null
                                                        ? "0%"
                                                        : `${Math.min(
                                                            100,
                                                            Math.max(0, item.score)
                                                        )}%`,
                                            }}
                                        />
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </section>

                {/* Skill Wise Scores */}
                <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                    <h2 className="text-lg font-bold text-gray-800 mb-5">
                        Skill-wise Performance
                    </h2>

                    {Object.keys(evaluation.skill_wise_scores || {}).length === 0 ? (
                        <p className="text-gray-500">
                            No skill-wise evaluation data available.
                        </p>
                    ) : (
                        <div className="space-y-5">
                            {Object.entries(evaluation.skill_wise_scores).map(
                                ([skill, data]) => (
                                    <div key={skill}>
                                        <div className="flex justify-between gap-3 mb-2">
                                            <div>
                                                <p className="font-semibold text-gray-800">
                                                    {skill}
                                                </p>

                                                <p className="text-xs text-gray-500">
                                                    {data.total_questions} question(s) · {data.rating}
                                                </p>
                                            </div>

                                            <span className="font-bold text-teal-700">
                                                {data.score}%
                                            </span>
                                        </div>

                                        <div className="w-full bg-gray-200 rounded-full h-2">
                                            <div
                                                className="bg-teal-600 h-2 rounded-full"
                                                style={{
                                                    width: `${Math.min(
                                                        100,
                                                        Math.max(0, data.score)
                                                    )}%`,
                                                }}
                                            />
                                        </div>
                                    </div>
                                )
                            )}
                        </div>
                    )}
                </section>

                {/* Strengths and Improvement Areas */}
                <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                        <div className="flex items-center gap-2 mb-5">
                            <CheckCircle className="text-green-600" />
                            <h2 className="text-lg font-bold text-gray-800">
                                Candidate Strengths
                            </h2>
                        </div>

                        {evaluation.overall_strengths?.length ? (
                            <ul className="space-y-3">
                                {evaluation.overall_strengths.map((item, index) => (
                                    <li
                                        key={index}
                                        className="flex gap-3 text-gray-700"
                                    >
                                        <CheckCircle
                                            size={18}
                                            className="text-green-600 shrink-0 mt-0.5"
                                        />
                                        <span>{item}</span>
                                    </li>
                                ))}
                            </ul>
                        ) : (
                            <p className="text-gray-500">
                                No strengths information available.
                            </p>
                        )}
                    </div>

                    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                        <div className="flex items-center gap-2 mb-5">
                            <AlertCircle className="text-orange-600" />
                            <h2 className="text-lg font-bold text-gray-800">
                                Areas to Improve
                            </h2>
                        </div>

                        {evaluation.areas_to_improve?.length ? (
                            <ul className="space-y-3">
                                {evaluation.areas_to_improve.map((item, index) => (
                                    <li
                                        key={index}
                                        className="flex gap-3 text-gray-700"
                                    >
                                        <AlertCircle
                                            size={18}
                                            className="text-orange-600 shrink-0 mt-0.5"
                                        />
                                        <span>{item}</span>
                                    </li>
                                ))}
                            </ul>
                        ) : (
                            <p className="text-gray-500">
                                No improvement areas available.
                            </p>
                        )}
                    </div>
                </section>

                {/* Recommendations */}
                <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                    <div className="flex items-center gap-2 mb-5">
                        <Lightbulb className="text-yellow-600" />

                        <h2 className="text-lg font-bold text-gray-800">
                            AI Recommendations
                        </h2>
                    </div>

                    {evaluation.recommendations?.length ? (
                        <ul className="space-y-3">
                            {evaluation.recommendations.map((item, index) => (
                                <li
                                    key={index}
                                    className="flex gap-3 text-gray-700"
                                >
                                    <span className="w-7 h-7 flex items-center justify-center rounded-full bg-yellow-50 text-yellow-700 text-sm font-semibold shrink-0">
                                        {index + 1}
                                    </span>

                                    <span className="pt-1">{item}</span>
                                </li>
                            ))}
                        </ul>
                    ) : (
                        <p className="text-gray-500">
                            No recommendations available.
                        </p>
                    )}
                </section>

                {/* Question-wise Evaluation */}
                <section className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                    <h2 className="text-lg font-bold text-gray-800 mb-5">
                        Question-wise Evaluation
                    </h2>

                    {evaluation.question_evaluations?.length ? (
                        <div className="space-y-5">
                            {evaluation.question_evaluations.map((item) => {
                                const question = session.questions?.find(
                                    (q) => q.question_number === item.question_number
                                );

                                const answer = session.answers?.find(
                                    (a) => a.question_number === item.question_number
                                );

                                return (
                                    <div
                                        key={item.question_number}
                                        className="border border-gray-200 rounded-xl p-5"
                                    >
                                        <div className="flex flex-wrap justify-between gap-3 mb-4">
                                            <div>
                                                <span className="text-sm font-semibold text-teal-700">
                                                    Question {item.question_number}
                                                </span>

                                                <h3 className="font-semibold text-gray-800 mt-1">
                                                    {question?.question ||
                                                        `Question ${item.question_number}`}
                                                </h3>

                                                <p className="text-sm text-gray-500 mt-1">
                                                    Skill: {item.skill || "General"}
                                                </p>
                                            </div>

                                            <span className="h-fit px-3 py-1 bg-teal-50 text-teal-700 rounded-full font-bold text-sm">
                                                {item.score}%
                                            </span>
                                        </div>

                                        <div className="mb-4">
                                            <p className="text-sm font-semibold text-gray-700 mb-1">
                                                Candidate Answer
                                            </p>

                                            <p className="text-sm text-gray-600 bg-gray-50 rounded-lg p-3 whitespace-pre-wrap">
                                                {answer?.answer || "No answer recorded."}
                                            </p>
                                        </div>

                                        {item.strengths?.length > 0 && (
                                            <div className="mb-4">
                                                <p className="text-sm font-semibold text-green-700 mb-2">
                                                    Strengths
                                                </p>

                                                <ul className="list-disc pl-5 text-sm text-gray-600 space-y-1">
                                                    {item.strengths.map((point, index) => (
                                                        <li key={index}>{point}</li>
                                                    ))}
                                                </ul>
                                            </div>
                                        )}

                                        {item.missing_points?.length > 0 && (
                                            <div className="mb-4">
                                                <p className="text-sm font-semibold text-orange-700 mb-2">
                                                    Missing Points
                                                </p>

                                                <ul className="list-disc pl-5 text-sm text-gray-600 space-y-1">
                                                    {item.missing_points.map((point, index) => (
                                                        <li key={index}>{point}</li>
                                                    ))}
                                                </ul>
                                            </div>
                                        )}

                                        {item.feedback && (
                                            <div className="mb-4">
                                                <p className="text-sm font-semibold text-gray-700 mb-1">
                                                    AI Feedback
                                                </p>

                                                <p className="text-sm text-gray-600">
                                                    {item.feedback}
                                                </p>
                                            </div>
                                        )}

                                        {item.improved_answer && (
                                            <div>
                                                <p className="text-sm font-semibold text-blue-700 mb-1">
                                                    Suggested Improved Answer
                                                </p>

                                                <p className="text-sm text-gray-600 bg-blue-50 rounded-lg p-3 whitespace-pre-wrap">
                                                    {item.improved_answer}
                                                </p>
                                            </div>
                                        )}
                                    </div>
                                );
                            })}
                        </div>
                    ) : (
                        <p className="text-gray-500">
                            No question-wise evaluation available.
                        </p>
                    )}
                </section>

                {/* Footer */}
                <div className="text-center text-sm text-gray-500 pb-4">
                    SmartHire AI · Interview Performance Report · Session #{session.id}
                </div>
            </main>
        </div>
    );
};

export default RecruiterInterviewReport;

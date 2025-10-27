import { useState, useEffect } from "react";
import axios from "axios";

interface FormPageProps {
  email: string;
}

export default function FormPage({ email }: FormPageProps) {
  const [questions, setQuestions] = useState<string[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  // Fetch questions on component mount
  useEffect(() => {
    const loadQuestions = async () => {
      setError("");
      setQuestions([]);
      setLoading(true);
      try {
        const res = await axios.get(`http://localhost:8000/get_questions?email=${email}`);
        if (res.data.questions && res.data.questions.length > 0) {
          setQuestions(res.data.questions);
          // Initialize answers
          const initial: Record<string, string> = {};
          res.data.questions.forEach((q: string) => { initial[q] = ""; });
          setAnswers(initial);
        } else {
          setError("No questions found for this email.");
        }
      } catch (err) {
        setError("Failed to fetch questions.");
      } finally {
        setLoading(false);
      }
    };
    loadQuestions();
  }, [email]);

  const handleChange = (q: string, value: string) => {
    setAnswers(prev => ({ ...prev, [q]: value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await axios.post("http://localhost:8000/submit_answers", { email, answers });
      setSubmitted(true);
    } catch (err) {
      setError("Failed to submit answers.");
    } finally {
      setLoading(false);
    }
  };

  if (submitted) return <h2 className="p-8 text-center">Thanks for submitting!</h2>;

  return (
    <div className="p-8 max-w-xl mx-auto">
      <h1 className="text-2xl font-bold mb-4">Your Questions</h1>
      {loading ? (
        <div className="text-center py-4">Loading...</div>
      ) : error ? (
        <div className="text-red-600 mt-2">{error}</div>
      ) : questions.length > 0 && (
        <form onSubmit={handleSubmit}>
          <h2 className="text-lg font-semibold mb-4">Questions for {email}</h2>
          {questions.map((q, i) => (
            <div key={i} className="mb-4">
              <label className="block font-semibold mb-1">{q}</label>
              <input
                type="text"
                className="border p-2 w-full rounded"
                onChange={(e) => handleChange(q, e.target.value)}
                required
              />
            </div>
          ))}
          <button
            type="submit"
            className="bg-blue-600 text-white px-4 py-2 rounded"
            disabled={loading}
          >
            {loading ? "Submitting..." : "Submit"}
          </button>
          {error && <div className="text-red-600 mt-2">{error}</div>}
        </form>
      )}
    </div>
  );
}

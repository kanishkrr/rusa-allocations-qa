import { useState } from "react";

// Local Vite talks to FastAPI on 8001. A production build uses the same host.
const API_URL = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? "http://127.0.0.1:8001" : "");
const URL_RE = /(https?:\/\/[^\s]+)/g;

// Turn bare URLs in the model answer into clickable links.
function AnswerText({ text }) {
  const parts = text.split(URL_RE);
  return (
    <p>
      {parts.map((part, index) => {
        if (!/^https?:\/\//.test(part)) return part;
        const href = part.replace(/[.,;:!?)]+$/, "");
        const trailing = part.slice(href.length);
        return (
          <span key={index}>
            <a href={href} target="_blank" rel="noreferrer">
              {href}
            </a>
            {trailing}
          </span>
        );
      })}
    </p>
  );
}

export default function App() {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    const text = question.trim();
    if (!text || loading) return;
    setLoading(true);
    setError("");
    setAnswer("");
    setSources([]);
    try {
      const response = await fetch(`${API_URL}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: text }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not get an answer.");
      setAnswer(data.answer);
      setSources(data.sources || []); // Source titles returned with the answer.
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <header>RUSA Allocations Chatbot</header>
      <main>
        <h1>Ask a question...</h1>
        <p className="subtitle">Answers come only from Allocations sources.</p>
        <form onSubmit={onSubmit}>
          <input
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            placeholder="What is SABO?"
          />
          <button type="submit" disabled={loading}>
            {loading ? "Asking..." : "Ask"}
          </button>
        </form>
        {error && <p className="error">{error}</p>}
        {loading && <p className="loading">Checking Allocations sources...</p>}
        {answer && (
          <section className="answer">
            <h2>Answer:</h2>
            <AnswerText text={answer} />
            {sources.length > 0 && (
              <p className="sources">Sources: {sources.join(" · ")}</p>
            )}
          </section>
        )}
      </main>
      <footer>Questions? Email rusa.allocations@gmail.com</footer>
    </>
  );
}

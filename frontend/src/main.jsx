import { createRoot } from "react-dom/client";
import App from "./App.jsx";
import "./index.css";

// Mount the single question-and-answer page.
createRoot(document.getElementById("root")).render(<App />);

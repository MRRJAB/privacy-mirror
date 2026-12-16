import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { AppProvider } from "../hooks/app";
import { WebApp } from "./WebApp";
import "./index.css";

const root = document.getElementById("root");
if (!root) throw new Error("Missing #root element");
createRoot(root).render(<StrictMode><AppProvider><WebApp /></AppProvider></StrictMode>);

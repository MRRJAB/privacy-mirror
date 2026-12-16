import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { useApp } from "../../hooks/app";
import { api, message } from "../../services/api";
import type { Detection, ImageAnalysis, RiskScore, VerificationReport } from "../../types";
import { NO_OPTIONS, type Options } from "./DetectionPanels";
import { EMPTY, fromDetections, historyReducer, stillVisible, toRequest, type Region } from "./regions";

export type Format = "png" | "jpeg" | "webp";
export interface Live {
  stage: string;
  textBoxes: [number, number, number, number][];
  detections: Detection[];
}
interface Output {
  blob: Blob;
  url: string;
  regions: Region[]; // the exact masks written in the file
  risk: RiskScore;
  settings: string;
}

export function useStudio() {
  const { prefs, refresh } = useApp();
  const [source, setSource] = useState<{ file: Blob; url: string; name: string } | null>(null);
  const [live, setLive] = useState<Live | null>(null);
  const [analysis, setAnalysis] = useState<ImageAnalysis | null>(null);
  const [output, setOutput] = useState<Output | null>(null);
  const [report, setReport] = useState<VerificationReport | null>(null);
  const [busy, setBusy] = useState<"protect" | "verify" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [format, setFormat] = useState<Format>("png");
  const [options, setOptions] = useState<Options>(NO_OPTIONS);
  const [used, setUsed] = useState<Options>(NO_OPTIONS); // by the analysis on the screen
  const [history, dispatch] = useReducer(historyReducer, EMPTY);
  const abort = useRef<AbortController | null>(null);
  const urls = useRef<string[]>([]);
  /** Changes with every picture: an answer that arrives late must never be attached to the next picture. */
  const current = useRef(0);

  const keepUrl = (blob: Blob) => {
    const url = URL.createObjectURL(blob);
    urls.current.push(url);
    return url;
  };
  const release = () => {
    urls.current.forEach((u) => URL.revokeObjectURL(u));
    urls.current = [];
  };
  useEffect(() => () => {
    abort.current?.abort();
    release();
  }, []);

  const reset = useCallback(() => {
    current.current += 1;
    abort.current?.abort();
    release();
    setSource(null);
    setLive(null);
    setAnalysis(null);
    setOutput(null);
    setReport(null);
    setError(null);
    setBusy(null);
    dispatch({ type: "load", regions: [] });
  }, []);

  const analyze = useCallback(async (file: Blob, name: string) => {
    reset();
    const controller = new AbortController();
    abort.current = controller;
    setSource({ file, url: keepUrl(file), name });
    setUsed(options);
    setLive({ stage: "start", textBoxes: [], detections: [] });
    try {
      await api.analyzeImage(file, prefs.policy, prefs.mode, options, (e) => {
        if (controller.signal.aborted) return;
        if (e.type === "stage" && e.status === "running") setLive((l) => l && { ...l, stage: e.stage });
        else if (e.type === "text_regions") setLive((l) => l && { ...l, textBoxes: e.boxes });
        else if (e.type === "detections") setLive((l) => l && { ...l, detections: [...l.detections, ...e.items] });
        else if (e.type === "result") {
          setAnalysis(e.result);
          dispatch({ type: "load", regions: fromDetections(e.result.detections) });
        }
      }, controller.signal);
    } catch (e) {
      if (controller.signal.aborted) return;
      setError(message(e));
      void refresh();
    }
    if (!controller.signal.aborted) setLive(null);
  }, [prefs.policy, prefs.mode, options, refresh, reset]);

  const settings = `${prefs.style}/${prefs.padding}/${format}`;

  const protect = useCallback(async (regions: Region[]) => {
    if (!source || !analysis) return;
    const mine = current.current;
    setBusy("protect");
    setError(null);
    try {
      const [blob, risk] = await Promise.all([
        api.redactImage(source.file, { regions: toRequest(regions), style: prefs.style, padding: prefs.padding, format }),
        api.risk({ remaining: stillVisible(regions, analysis.detections, prefs.style, prefs.padding), engines: analysis.engines, metadata: [], limits: analysis.limits ?? [] }),
      ]);
      if (mine !== current.current) return;
      setOutput({ blob, url: keepUrl(blob), regions, risk, settings });
      setReport(null);
    } catch (e) {
      if (mine === current.current) setError(message(e));
    } finally {
      if (mine === current.current) setBusy(null);
    }
  }, [source, analysis, prefs.style, prefs.padding, format, settings]);

  const protectAll = useCallback(() => {
    const all = history.present.map((r) => ({ ...r, masked: true }));
    if (history.present.some((r) => !r.masked)) dispatch({ type: "commit", regions: all });
    return protect(all);
  }, [history.present, protect]);

  const verify = useCallback(async () => {
    if (!output) return;
    const mine = current.current;
    setBusy("verify");
    setError(null);
    try {
      const result = await api.verifyImage(output.blob, {
        regions: toRequest(output.regions), style: prefs.style, policy_id: prefs.policy, mode: prefs.mode, detection: used,
      });
      if (mine === current.current) setReport(result);
    } catch (e) {
      if (mine === current.current) setError(message(e));
    } finally {
      if (mine === current.current) setBusy(null);
    }
  }, [output, prefs.style, prefs.policy, prefs.mode, used]);

  return {
    source, live, analysis, output, report, busy, error, format, setFormat, reset, analyze, protect, protectAll, verify,
    options, setOptions, regions: history.present,
    commit: (regions: Region[]) => dispatch({ type: "commit", regions }),
    undo: () => dispatch({ type: "undo" }), redo: () => dispatch({ type: "redo" }),
    canUndo: history.past.length > 0, canRedo: history.future.length > 0,
    /** The findings come from other settings than the ones selected now. */
    outdated: analysis !== null && (JSON.stringify(options) !== JSON.stringify(used) || analysis.policy_id !== prefs.policy || analysis.mode !== prefs.mode),
    /** The masks or the settings changed since the protected file was written. */
    stale: output !== null && (output.regions !== history.present && JSON.stringify(output.regions) !== JSON.stringify(history.present)
      || output.settings !== settings),
  };
}

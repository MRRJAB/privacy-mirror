import { Moon, Sun } from "lucide-react";
import { Logo } from "../components/Shell";
import { IconButton, Notice } from "../components/ui";
import { LANGUAGES, useApp, type Language } from "../hooks/app";
import { Screenshot } from "../pages/Screenshot";

/** The screenshot studio of the desktop application, with the engine of the browser edition. */
export function WebApp() {
  const { prefs, setPrefs } = useApp();
  const dark = prefs.theme === "dark";
  return (
    <div className="min-h-dvh">
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-[1500px] flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 sm:px-7">
          <a href="../" className="flex items-center gap-2.5 font-semibold tracking-tight">
            <Logo />Privacy Mirror <span className="rounded-md border border-line px-1.5 py-0.5 text-xs font-medium text-muted">Web</span>
          </a>
          <div className="ms-auto flex items-center gap-1">
            <select aria-label="Language" value={prefs.language} onChange={(e) => setPrefs({ language: e.target.value as Language })}
              className="min-h-9 rounded-lg border border-line bg-raised px-2.5 py-1.5 text-sm">
              {Object.entries(LANGUAGES).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
            <IconButton label={dark ? "Light theme" : "Dark theme"} onClick={() => setPrefs({ theme: dark ? "light" : "dark" })}>
              {dark ? <Sun className="size-4.5" /> : <Moon className="size-4.5" />}
            </IconButton>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-[1500px] space-y-5 px-4 py-6 sm:px-7">
        <Notice>
          Your picture stays in this tab. Your browser reads it, masks it and writes the new file; nothing is uploaded or stored.
          This edition finds less than{" "}
          <a className="text-accent underline underline-offset-2" href="../#editions">Privacy Mirror Desktop</a>: no faces, no QR codes, fewer names.
          Look at the whole picture and add your own masks before you share it.
        </Notice>
        <Screenshot />
      </main>
    </div>
  );
}

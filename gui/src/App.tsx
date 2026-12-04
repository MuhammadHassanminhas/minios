import { useEffect, useState } from "react";
import Advisor from "./Advisor";
import Benchmark from "./Benchmark";
import Deadlock from "./Deadlock";
import Memory from "./Memory";
import Overview from "./Overview";
import Probe from "./Probe";
import { PANELS } from "./panels";
import Scheduler from "./Scheduler";
import StatusBar from "./StatusBar";
import SyncLab from "./SyncLab";
import Terminal from "./Terminal";
import { useTheme } from "./theme";

function panelFromHash() {
  return PANELS.find((panel) => `#${panel.id}` === window.location.hash) ?? PANELS[0];
}

export default function App() {
  const [panel, setPanel] = useState(panelFromHash);
  const { theme, toggle } = useTheme();

  useEffect(() => {
    const follow = () => setPanel(panelFromHash());
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);

  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex items-center justify-between border-b border-line px-4 py-3">
        <h1 className="text-lg font-semibold">MiniOS</h1>
        <button type="button" onClick={toggle} className="rounded border border-line px-3 py-1 text-sm">
          {theme === "light" ? "Dark theme" : "Light theme"}
        </button>
      </header>
      <div className="flex flex-1 flex-col sm:flex-row">
        <nav aria-label="Panels" className="border-line max-sm:border-b sm:w-44 sm:border-r">
          <ul className="flex flex-wrap sm:flex-col">
            {PANELS.map((item) => (
              <li key={item.id}>
                <a
                  href={`#${item.id}`}
                  aria-current={item === panel ? "page" : undefined}
                  className="block px-4 py-2 text-sm text-muted hover:bg-subtle aria-[current=page]:bg-subtle aria-[current=page]:font-semibold aria-[current=page]:text-ink"
                >
                  {item.title}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <main className="min-w-0 flex-1 p-6">
          <h2 className="text-xl font-semibold">{panel.title}</h2>
          <div hidden={panel.id !== "terminal"}>
            <Terminal active={panel.id === "terminal"} />
          </div>
          <div hidden={panel.id !== "scheduler"}>
            <Scheduler />
          </div>
          <div hidden={panel.id !== "advisor"}>
            <Advisor />
          </div>
          <div hidden={panel.id !== "overview"}>
            <Overview active={panel.id === "overview"} />
          </div>
          <div hidden={panel.id !== "sync"}>
            <SyncLab active={panel.id === "sync"} />
          </div>
          <div hidden={panel.id !== "deadlock"}>
            <Deadlock />
          </div>
          <div hidden={panel.id !== "memory"}>
            <Memory active={panel.id === "memory"} />
          </div>
          <div hidden={panel.id !== "probe"}>
            <Probe active={panel.id === "probe"} />
          </div>
          <div hidden={panel.id !== "benchmark"}>
            <Benchmark active={panel.id === "benchmark"} />
          </div>
          {!["terminal", "scheduler", "advisor", "overview", "sync", "deadlock", "memory", "probe", "benchmark"].includes(panel.id) && (
            <p className="mt-2 text-sm text-muted">This panel is not built yet (task {panel.task}).</p>
          )}
        </main>
      </div>
      <StatusBar />
    </div>
  );
}

import { TopNavigation } from './components/layout/TopNavigation';
import { ResearchSidebar } from './components/layout/ResearchSidebar';
import { MainCanvas } from './components/layout/MainCanvas';
import { AIAssistantPanel } from './components/layout/AIAssistantPanel';
import { ResearchTimeline } from './components/layout/ResearchTimeline';
import { useAnimeGlass } from './lib/useAnimeGlass';
import { motion, AnimatePresence } from 'framer-motion';
import { useRef, useState } from 'react';

function App() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [aiPanelOpen, setAiPanelOpen] = useState(true);
  const appRef = useRef<HTMLDivElement>(null);

  useAnimeGlass(appRef);

  return (
    <div ref={appRef} className="h-screen w-screen flex flex-col overflow-hidden text-ink">
      <div className="ambient-stage fixed inset-0 -z-10">
        <div className="ambient-mesh" />
        <div className="ambient-grid" />
        <div className="ambient-sheen" data-animate="sheen" />
      </div>

      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:top-4 focus:left-4 focus:z-50 focus:px-4 focus:py-2 focus:bg-primary focus:text-paper focus:rounded-md"
      >
        Skip to main content
      </a>

      <TopNavigation
        onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
        onToggleAIPanel={() => setAiPanelOpen(!aiPanelOpen)}
      />

      <div className="flex-1 flex overflow-hidden gap-3 px-3 pb-3">
        <AnimatePresence mode="wait">
          {sidebarOpen && (
            <motion.div
              initial={{ width: 0, opacity: 0 }}
              animate={{ width: 256, opacity: 1 }}
              exit={{ width: 0, opacity: 0 }}
              transition={{ duration: 0.3, ease: 'easeInOut' }}
              className="hidden md:block overflow-hidden"
              data-animate="reveal"
            >
              <ResearchSidebar />
            </motion.div>
          )}
        </AnimatePresence>

        <main id="main-content" className="flex-1 min-w-0" role="main" aria-label="Research workspace" data-animate="reveal">
          <MainCanvas />
        </main>

        <AnimatePresence mode="wait">
          {aiPanelOpen && (
            <motion.div
              initial={{ width: 0, opacity: 0 }}
              animate={{ width: 320, opacity: 1 }}
              exit={{ width: 0, opacity: 0 }}
              transition={{ duration: 0.3, ease: 'easeInOut' }}
              className="hidden lg:block overflow-hidden"
              data-animate="reveal"
            >
              <AIAssistantPanel />
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <ResearchTimeline />

      <nav className="md:hidden fixed bottom-0 left-0 right-0 glass-panel border-t border-white/30 px-6 py-3 z-50" role="navigation" aria-label="Mobile navigation">
        <div className="flex items-center justify-around">
          {[
            { icon: '📚', label: 'Topics', action: () => setSidebarOpen(true) },
            { icon: '📊', label: 'Canvas', action: () => { } },
            { icon: '🤖', label: 'AI', action: () => setAiPanelOpen(true) },
            { icon: '⏱️', label: 'Timeline', action: () => { } },
          ].map((item) => (
            <button
              key={item.label}
              onClick={item.action}
              className="flex flex-col items-center gap-1 px-3 py-1 rounded-lg hover:bg-primary/5 transition-colors"
              aria-label={item.label}
            >
              <span className="text-xl">{item.icon}</span>
              <span className="text-xs text-secondary">{item.label}</span>
            </button>
          ))}
        </div>
      </nav>
    </div>
  );
}

export default App;

import { useState } from 'react';
import type { ResearchTopic } from '../../types';
import { motion, AnimatePresence, type Variants } from 'framer-motion';

// Mock data for demonstration
const mockTopics: ResearchTopic[] = [
    { id: '1', name: 'Machine Learning in Healthcare', paperCount: 24, isActive: true },
    { id: '2', name: 'Quantum Computing Algorithms', paperCount: 18, isActive: false },
    { id: '3', name: 'Sustainable Energy Solutions', paperCount: 31, isActive: false },
    { id: '4', name: 'Neural Network Architectures', paperCount: 42, isActive: false },
];

const sidebarVariants: Variants = {
    hidden: { x: -20, opacity: 0 },
    visible: {
        x: 0,
        opacity: 1,
        transition: { duration: 0.4, ease: 'easeOut' },
    },
};

const itemVariants = {
    hidden: { x: -10, opacity: 0 },
    visible: (i: number) => ({
        x: 0,
        opacity: 1,
        transition: { delay: 0.1 + i * 0.06, duration: 0.25 }
    })
};

export function ResearchSidebar() {
    const [topics] = useState<ResearchTopic[]>(mockTopics);
    const [activeId, setActiveId] = useState<string>('1');

    const getTopicIcon = (name: string) => {
        if (name.includes('Machine Learning')) return '🧠';
        if (name.includes('Quantum')) return '⚛️';
        if (name.includes('Energy')) return '🌱';
        if (name.includes('Neural')) return '🔮';
        return '📚';
    };

    return (
        <motion.aside
            variants={sidebarVariants}
            initial="hidden"
            animate="visible"
            className="w-64 h-full glass-panel glass-edge rounded-2xl p-4 flex flex-col"
            role="complementary"
            aria-label="Research topics sidebar"
        >
            <div className="flex items-center gap-3 mb-6">
                <div className="w-9 h-9 rounded-2xl bg-gradient-to-br from-[#071018] to-[#43c6ac] flex items-center justify-center shadow-md">
                    <svg className="w-4 h-4 text-paper" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
                    </svg>
                </div>
                <div>
                    <h2 className="text-sm font-semibold text-ink">Research Topics</h2>
                    <p className="text-xs text-secondary">{topics.length} watched</p>
                </div>
            </div>

            <div className="relative mb-4">
                <svg className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
                <input
                    type="search"
                    placeholder="Search topics..."
                    className="w-full pl-10 pr-4 py-2.5 bg-white/36 border border-white/50 rounded-2xl text-sm text-ink placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent/40 transition-all"
                    aria-label="Search research topics"
                />
            </div>

            <nav className="flex-1 overflow-y-auto space-y-1.5" role="navigation" aria-label="Topic list">
                <AnimatePresence>
                    {topics.map((topic, i) => (
                        <motion.button
                            key={topic.id}
                            custom={i}
                            variants={itemVariants}
                            initial="hidden"
                            animate="visible"
                            onClick={() => setActiveId(topic.id)}
                            whileHover={{ x: 4 }}
                            whileTap={{ scale: 0.98 }}
                            className={`
                w-full text-left p-3 rounded-2xl transition-all duration-200 relative group
                ${activeId === topic.id
                                    ? 'bg-gradient-to-r from-[#071018] via-[#133243] to-[#235f64] text-paper shadow-lg'
                                    : 'hover:bg-white/48 text-ink'
                                }
              `}
                            aria-current={activeId === topic.id ? 'true' : undefined}
                        >
                            <div className="flex items-center gap-3">
                                <span className="text-lg" role="img" aria-hidden="true">
                                    {getTopicIcon(topic.name)}
                                </span>
                                <div className="flex-1 min-w-0">
                                    <span className="text-sm font-medium block truncate">{topic.name}</span>
                                    <span className={`
                    text-xs mt-0.5 block
                    ${activeId === topic.id ? 'text-paper/70' : 'text-secondary'}
                  `}>
                                        {topic.paperCount} papers
                                    </span>
                                </div>
                                {activeId !== topic.id && (
                                    <motion.span
                                        initial={{ opacity: 0 }}
                                        whileHover={{ opacity: 1 }}
                                        className="text-xs text-secondary"
                                    >
                                        →
                                    </motion.span>
                                )}
                            </div>
                        </motion.button>
                    ))}
                </AnimatePresence>
            </nav>

            <motion.button
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.4 }}
                whileHover={{ scale: 1.02, backgroundColor: 'rgba(0,0,0,0.02)' }}
                whileTap={{ scale: 0.98 }}
                className="
          mt-4 w-full p-3 rounded-2xl border border-dashed border-white/55 bg-white/18
          text-secondary text-sm font-medium
          hover:border-accent/60 hover:text-primary transition-all
          flex items-center justify-center gap-2
        "
                aria-label="Create new research topic"
            >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                </svg>
                New Topic
            </motion.button>
        </motion.aside>
    );
}

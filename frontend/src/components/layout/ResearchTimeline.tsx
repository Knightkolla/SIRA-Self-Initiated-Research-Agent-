import type { TimelineMilestone } from '../../types';
import { motion } from 'framer-motion';

// Mock milestones for demonstration
const mockMilestones: TimelineMilestone[] = [
    { id: '1', year: 2023, title: 'Transformer Breakthrough', description: 'Major advancement in NLP', type: 'breakthrough' },
    { id: '2', year: 2024, title: 'Fusion Energy Milestone', description: 'Net energy gain achieved', type: 'milestone' },
    { id: '3', year: 2024, title: 'GPT-4 Architecture', description: 'New capabilities unlocked', type: 'discovery' },
    { id: '4', year: 2024, title: 'Quantum Supremacy', description: 'New qubit record', type: 'breakthrough' },
    { id: '5', year: 2025, title: 'AGI Research Progress', description: 'Major milestones reached', type: 'milestone' },
];

const getTypeStyles = (type: string) => {
    const styles: Record<string, { bg: string; icon: string }> = {
        breakthrough: { bg: 'from-emerald-500 to-teal-600', icon: '🚀' },
        milestone: { bg: 'from-blue-500 to-indigo-600', icon: '🎯' },
        discovery: { bg: 'from-purple-500 to-violet-600', icon: '💡' },
    };
    return styles[type] || styles.milestone;
};

export function ResearchTimeline() {
    return (
        <motion.div
            initial={{ y: 30, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ duration: 0.4, ease: 'easeOut' }}
            className="h-32 glass-panel glass-edge rounded-2xl mx-3 mb-3 px-6 py-4"
            role="region"
            aria-label="Research timeline"
            data-animate="reveal"
        >
            <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-2xl bg-gradient-to-br from-[#071018] to-[#43c6ac] flex items-center justify-center shadow-md">
                        <svg className="w-4 h-4 text-paper" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                    </div>
                    <div>
                        <h3 className="text-sm font-semibold text-ink">Research Timeline</h3>
                        <p className="text-xs text-secondary">{mockMilestones.length} milestones</p>
                    </div>
                </div>
                <div className="flex items-center gap-2">
                    <motion.button
                        whileHover={{ scale: 1.1, x: -2 }}
                        whileTap={{ scale: 0.9 }}
                        className="p-2 rounded-xl hover:bg-white/45 transition-colors"
                        aria-label="Previous milestone"
                    >
                        <svg className="w-4 h-4 text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
                        </svg>
                    </motion.button>
                    <motion.button
                        whileHover={{ scale: 1.1, x: 2 }}
                        whileTap={{ scale: 0.9 }}
                        className="p-2 rounded-xl hover:bg-white/45 transition-colors"
                        aria-label="Next milestone"
                    >
                        <svg className="w-4 h-4 text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                        </svg>
                    </motion.button>
                </div>
            </div>

            {/* Timeline Track */}
            <div className="relative">
                <div className="absolute top-3 left-0 right-0 h-0.5 bg-gradient-to-r from-transparent via-white/70 to-transparent" />

                <div className="flex items-start gap-6 overflow-x-auto pb-2 scrollbar-thin">
                    {mockMilestones.map((milestone, index) => {
                        const { bg, icon } = getTypeStyles(milestone.type);
                        return (
                            <motion.div
                                key={milestone.id}
                                initial={{ opacity: 0, y: 10 }}
                                animate={{ opacity: 1, y: 0 }}
                                transition={{ delay: 0.2 + index * 0.08 }}
                                className="flex-shrink-0 flex flex-col items-center group cursor-pointer"
                            >
                                {/* Dot */}
                                <motion.div
                                    whileHover={{ scale: 1.2 }}
                                    className={`
                    w-6 h-6 rounded-full flex items-center justify-center text-xs shadow-lg z-10
                    bg-gradient-to-br ${bg} text-white
                  `}
                                    title={milestone.type}
                                >
                                    {icon}
                                </motion.div>

                                {/* Connector Line */}
                                <div className="w-0.5 h-2 bg-border/30" />

                                {/* Card */}
                                <motion.div
                                    whileHover={{ scale: 1.03, y: -2 }}
                                    className="glass-dark px-4 py-2.5 rounded-2xl min-w-[140px] max-w-[160px] shadow-lg"
                                >
                                    <div className="text-[10px] text-secondary/70 font-medium mb-0.5">{milestone.year}</div>
                                    <div className="text-xs text-paper font-medium truncate">{milestone.title}</div>
                                </motion.div>
                            </motion.div>
                        );
                    })}

                    <motion.div
                        initial={{ opacity: 0 }}
                        animate={{ opacity: 1 }}
                        transition={{ delay: 0.8 }}
                        className="flex-shrink-0 flex items-center justify-center w-10 h-10 rounded-full bg-white/28 border border-dashed border-white/60"
                    >
                        <svg className="w-4 h-4 text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                        </svg>
                    </motion.div>
                </div>
            </div>
        </motion.div>
    );
}

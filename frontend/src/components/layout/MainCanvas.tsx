import { PaperCard } from '../cards/PaperCard';
import { KnowledgeGraph } from '../graph/KnowledgeGraph';
import type { Paper } from '../../types';
import { motion } from 'framer-motion';

const mockPapers: Paper[] = [
    {
        id: '1',
        title: 'Generative AI for Drug Discovery',
        abstract: 'Mini abstract: Generative AI for Drug discovery combines advanced simulation techniques with machine learning to predict molecular behavior...',
        authors: ['A. Liu', 'B. Stevens'],
        publicationDate: 'May, 2024',
        citationCount: 142,
        source: 'Nature',
    },
    {
        id: '2',
        title: 'Climate Change Mitigation Strategies',
        abstract: 'Mini abstract: Climate energy ecosystems present complex challenges requiring interdisciplinary approaches to carbon reduction...',
        authors: ['M. R. Dutch'],
        publicationDate: 'May, 2024',
        citationCount: 89,
        source: 'Science',
    },
];

const metrics = [
    { label: 'Signal score', value: '92', detail: 'Rank quality' },
    { label: 'New papers', value: '231', detail: 'Last crawl' },
    { label: 'Gaps found', value: '14', detail: 'High confidence' },
];

const containerVariants = {
    hidden: { opacity: 0 },
    visible: {
        opacity: 1,
        transition: {
            staggerChildren: 0.1,
            delayChildren: 0.2
        }
    }
};

export function MainCanvas() {
    return (
        <motion.main
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.4 }}
            className="flex-1 h-full overflow-hidden flex flex-col gap-4"
        >
            <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.1 }}
                className="glass-panel glass-edge rounded-2xl px-5 py-4"
                data-animate="reveal"
            >
                <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                    <div>
                        <p className="text-xs uppercase tracking-[0.22em] text-secondary">Research command</p>
                        <h2 className="mt-1 text-2xl font-semibold text-ink">Literature intelligence workspace</h2>
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                        {metrics.map((metric) => (
                            <div key={metric.label} className="rounded-2xl border border-white/45 bg-white/32 px-4 py-3 shadow-sm">
                                <div className="text-xl font-semibold text-primary">{metric.value}</div>
                                <div className="text-[11px] font-medium text-ink/70">{metric.label}</div>
                                <div className="text-[10px] text-secondary">{metric.detail}</div>
                            </div>
                        ))}
                    </div>
                </div>
            </motion.div>

            <motion.div
                variants={containerVariants}
                initial="hidden"
                animate="visible"
                className="grid grid-cols-1 lg:grid-cols-2 gap-4"
                data-animate="reveal"
            >
                {mockPapers.map((paper, index) => (
                    <PaperCard key={paper.id} paper={paper} index={index} />
                ))}
            </motion.div>

            <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.4 }}
                className="flex-1 min-h-[300px]"
                data-animate="reveal"
            >
                <KnowledgeGraph />
            </motion.div>
        </motion.main>
    );
}

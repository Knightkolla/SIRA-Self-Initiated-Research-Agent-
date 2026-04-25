import type { Paper } from '../../types';
import { Button } from '../ui/Button';
import { motion } from 'framer-motion';

interface PaperCardProps {
    paper: Paper;
    index?: number;
}

export function PaperCard({ paper, index = 0 }: PaperCardProps) {
    const getSourceColor = (source: string) => {
        const colors: Record<string, string> = {
            'Nature': 'from-emerald-500 to-teal-600',
            'Science': 'from-blue-500 to-indigo-600',
            'ArXiv': 'from-orange-500 to-red-600',
            'default': 'from-secondary to-ink'
        };
        return colors[source] || colors.default;
    };

    return (
        <motion.article
            initial={{ opacity: 0, y: 20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{
                duration: 0.4,
                delay: index * 0.1,
                ease: [0.25, 0.46, 0.45, 0.94]
            }}
            whileHover={{
                scale: 1.02,
                transition: { duration: 0.2 }
            }}
            className="glass-dark glass-edge liquid-card p-5 cursor-pointer group overflow-hidden"
            role="article"
            aria-labelledby={`paper-title-${paper.id}`}
            data-animate="float"
        >
            <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-2">
                    <span className={`sheen-chip px-2.5 py-1 rounded-full text-xs font-medium text-white bg-gradient-to-r ${getSourceColor(paper.source)}`} data-animate="sheen">
                        {paper.source}
                    </span>
                    <span className="text-xs text-paper/50">{paper.publicationDate}</span>
                </div>
                <motion.button
                    className="text-secondary/50 hover:text-paper transition-colors p-1"
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.95 }}
                    aria-label="More options"
                >
                    <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                        <path d="M12 8c1.1 0 2-.9 2-2s-.9-2-2-2-2 .9-2 2 .9 2 2 2zm0 2c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zm0 6c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2z" />
                    </svg>
                </motion.button>
            </div>

            <h3
                id={`paper-title-${paper.id}`}
                className="text-lg font-semibold text-paper mb-2 leading-snug group-hover:text-white transition-colors"
            >
                {paper.title}
            </h3>

            <p className="text-sm text-paper/68 mb-4 line-clamp-2 leading-relaxed">
                {paper.abstract}
            </p>

            <div className="flex items-center gap-4 mb-4 text-xs">
                <div className="flex items-center gap-2">
                    <div className="flex -space-x-2">
                        {paper.authors.slice(0, 3).map((author, i) => (
                            <div
                                key={i}
                                className="w-6 h-6 rounded-full bg-gradient-to-br from-white/50 to-white/10 border-2 border-primary flex items-center justify-center"
                                title={author}
                            >
                                <span className="text-[10px] font-medium text-paper">
                                    {author.charAt(0)}
                                </span>
                            </div>
                        ))}
                    </div>
                    <span className="text-paper/55">{paper.authors.join(', ')}</span>
                </div>
            </div>

            <div className="hairline h-px w-full mb-4" />

            <div className="flex items-center gap-4 mb-5 text-xs text-paper/50">
                <span className="flex items-center gap-1">
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
                    </svg>
                    {paper.citationCount} citations
                </span>
                <span className="flex items-center gap-1">
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                    </svg>
                    2.4k views
                </span>
            </div>

            <div className="flex gap-2">
                <Button variant="outline" size="sm" className="flex-1 border-white/25 text-paper hover:bg-white hover:text-primary font-medium">
                    <svg className="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
                    </svg>
                    Read
                </Button>
                <Button variant="outline" size="sm" className="flex-1 border-white/25 text-paper hover:bg-white hover:text-primary font-medium">
                    <svg className="w-4 h-4 mr-1.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3" />
                    </svg>
                    Cite
                </Button>
                <Button variant="outline" size="sm" className="px-3 border-white/25 text-paper hover:bg-white hover:text-primary">
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4.318 6.318a4.5 4.5 0 000 6.364L12 20.364l7.682-7.682a4.5 4.5 0 00-6.364-6.364L12 7.636l-1.318-1.318a4.5 4.5 0 00-6.364 0z" />
                    </svg>
                </Button>
            </div>
        </motion.article>
    );
}

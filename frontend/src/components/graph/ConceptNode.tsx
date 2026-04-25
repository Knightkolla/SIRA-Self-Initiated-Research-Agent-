import { memo } from 'react';
import { Handle, Position, type Node, type NodeProps } from '@xyflow/react';
import { motion } from 'framer-motion';

export interface ConceptNodeData extends Record<string, unknown> {
    label: string;
    type: 'topic' | 'paper' | 'concept';
    paperCount?: number;
}

export type ConceptNodeType = Node<ConceptNodeData, 'concept'>;

export const ConceptNode = memo(({ data }: NodeProps<ConceptNodeType>) => {
    const getNodeStyles = () => {
        switch (data.type) {
            case 'topic':
                return 'bg-[#071018]/90 text-paper border-accent/70';
            case 'paper':
                return 'bg-white/82 text-ink border-white/80';
            case 'concept':
            default:
                return 'bg-accent/22 text-paper border-accent/45';
        }
    };

    return (
        <motion.div
            initial={{ scale: 0, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ type: 'spring', damping: 20, stiffness: 300 }}
            className={`px-4 py-2 rounded-2xl border shadow-lg backdrop-blur-xl ${getNodeStyles()}`}
        >
            <Handle type="target" position={Position.Top} className="!bg-secondary" />

            <div className="flex flex-col items-center min-w-[80px]">
                <span className="text-sm font-medium text-center">{data.label}</span>
                {data.paperCount !== undefined && (
                    <span className="text-xs opacity-70 mt-1">{data.paperCount} papers</span>
                )}
            </div>

            <Handle type="source" position={Position.Bottom} className="!bg-secondary" />
        </motion.div>
    );
});

ConceptNode.displayName = 'ConceptNode';

import { useCallback, useMemo } from 'react';
import {
    ReactFlow,
    Background,
    Controls,
    MiniMap,
    useNodesState,
    useEdgesState,
    addEdge,
    type Connection,
    type Edge,
    MarkerType,
    BackgroundVariant,
    type NodeTypes,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import { ConceptNode, type ConceptNodeType } from './ConceptNode';

const nodeTypes: NodeTypes = {
    concept: ConceptNode,
};

const initialNodes: ConceptNodeType[] = [
    { id: '1', type: 'concept', position: { x: 0, y: 0 }, data: { label: 'Machine Learning', type: 'topic', paperCount: 24 } },
    { id: '2', type: 'concept', position: { x: -150, y: 100 }, data: { label: 'Neural Networks', type: 'concept' } },
    { id: '3', type: 'concept', position: { x: 150, y: 100 }, data: { label: 'Deep Learning', type: 'concept' } },
    { id: '4', type: 'concept', position: { x: -200, y: 200 }, data: { label: 'CNNs', type: 'paper', paperCount: 8 } },
    { id: '5', type: 'concept', position: { x: -100, y: 200 }, data: { label: 'RNNs', type: 'paper', paperCount: 6 } },
    { id: '6', type: 'concept', position: { x: 100, y: 200 }, data: { label: 'Transformers', type: 'paper', paperCount: 12 } },
    { id: '7', type: 'concept', position: { x: 200, y: 200 }, data: { label: 'GANs', type: 'paper', paperCount: 5 } },
];

const initialEdges: Edge[] = [
    { id: 'e1-2', source: '1', target: '2', animated: true, markerEnd: { type: MarkerType.ArrowClosed } },
    { id: 'e1-3', source: '1', target: '3', animated: true, markerEnd: { type: MarkerType.ArrowClosed } },
    { id: 'e2-4', source: '2', target: '4', markerEnd: { type: MarkerType.ArrowClosed } },
    { id: 'e2-5', source: '2', target: '5', markerEnd: { type: MarkerType.ArrowClosed } },
    { id: 'e3-6', source: '3', target: '6', markerEnd: { type: MarkerType.ArrowClosed } },
    { id: 'e3-7', source: '3', target: '7', markerEnd: { type: MarkerType.ArrowClosed } },
];

export function KnowledgeGraph() {
    const [nodes, , onNodesChange] = useNodesState(initialNodes);
    const [edges, setEdges, onEdgesChange] = useEdgesState(initialEdges);

    const onConnect = useCallback(
        (connection: Connection) => setEdges((eds) => addEdge(connection, eds)),
        [setEdges]
    );

    const defaultEdgeOptions = useMemo(
        () => ({
            style: { stroke: 'rgba(152, 223, 218, 0.74)', strokeWidth: 2 },
            type: 'smoothstep',
        }),
        []
    );

    return (
        <div className="h-full w-full glass-dark glass-edge rounded-2xl overflow-hidden">
            <div className="flex items-center gap-2 p-4 border-b border-white/12">
                <svg className="w-5 h-5 text-accent" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.828 10.172a4 4 0 00-5.656 0l-4 4a4 4 0 105.656 5.656l1.102-1.101m-.758-4.899a4 4 0 005.656 0l4-4a4 4 0 00-5.656-5.656l-1.1 1.1" />
                </svg>
                <h3 className="text-sm font-semibold text-paper">Knowledge Graph</h3>
                <span className="text-xs text-paper/48 ml-auto">Drag to pan / Scroll to zoom</span>
            </div>

            <div className="h-[calc(100%-3.5rem)]">
                <ReactFlow
                    nodes={nodes}
                    edges={edges}
                    nodeTypes={nodeTypes}
                    onNodesChange={onNodesChange}
                    onEdgesChange={onEdgesChange}
                    onConnect={onConnect}
                    defaultEdgeOptions={defaultEdgeOptions}
                    fitView
                    fitViewOptions={{ padding: 0.4 }}
                    proOptions={{ hideAttribution: true }}
                >
                    <Background
                        variant={BackgroundVariant.Dots}
                        gap={20}
                        size={1}
                        color="rgba(255,255,255,0.18)"
                    />
                    <Controls
                        className="!bg-white/12 !border-white/20 !rounded-xl !backdrop-blur"
                        showInteractive={false}
                    />
                    <MiniMap
                        className="!bg-white/12 !rounded-xl !backdrop-blur"
                        nodeColor={(node) => {
                            const type = (node.data as { type?: string })?.type;
                            if (type === 'topic') return '#43c6ac';
                            if (type === 'paper') return '#f7fbff';
                            return '#8ec5d5';
                        }}
                    />
                </ReactFlow>
            </div>
        </div>
    );
}

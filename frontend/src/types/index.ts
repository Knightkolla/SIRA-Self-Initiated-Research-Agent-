// SIRA TypeScript Types

export interface ResearchTopic {
    id: string;
    name: string;
    paperCount: number;
    isActive: boolean;
}

export interface Paper {
    id: string;
    title: string;
    abstract: string;
    authors: string[];
    publicationDate: string;
    thumbnailUrl?: string;
    citationCount: number;
    source: string;
}

export interface GraphNode {
    id: string;
    label: string;
    type: 'topic' | 'paper' | 'concept';
    x?: number;
    y?: number;
}

export interface GraphEdge {
    id: string;
    source: string;
    target: string;
    label?: string;
}

export interface ChatMessage {
    id: string;
    role: 'user' | 'assistant';
    content: string;
    timestamp: Date;
}

export interface TimelineMilestone {
    id: string;
    year: number;
    title: string;
    description: string;
    type: 'breakthrough' | 'milestone' | 'discovery';
}

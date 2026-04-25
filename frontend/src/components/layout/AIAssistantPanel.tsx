import { useState, useRef, useEffect } from 'react';
import type { ChatMessage } from '../../types';
import { Button } from '../ui/Button';
import { motion, AnimatePresence, type Variants } from 'framer-motion';

// Mock messages for demonstration
const mockMessages: ChatMessage[] = [
    {
        id: '1',
        role: 'assistant',
        content: 'Hello! I\'m SIRA, your AI research assistant. I can help you discover research gaps, find connections between papers, and generate insights. How can I assist you today?',
        timestamp: new Date(),
    },
];

const messageVariants: Variants = {
    hidden: { opacity: 0, y: 10, scale: 0.95 },
    visible: {
        opacity: 1,
        y: 0,
        scale: 1,
        transition: { type: 'spring', damping: 25, stiffness: 300 },
    },
    exit: { opacity: 0, y: -10, scale: 0.95 },
};

const quickActions = [
    { label: 'Find research gaps', icon: '🔍' },
    { label: 'Summarize paper', icon: '📝' },
    { label: 'Compare authors', icon: '👥' },
];

export function AIAssistantPanel() {
    const [messages, setMessages] = useState<ChatMessage[]>(mockMessages);
    const [inputValue, setInputValue] = useState('');
    const [isTyping, setIsTyping] = useState(false);
    const messagesEndRef = useRef<HTMLDivElement>(null);
    const messageIdRef = useRef(2);

    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    };

    useEffect(() => {
        scrollToBottom();
    }, [messages]);

    const handleSend = (content?: string) => {
        const messageText = content || inputValue;
        if (!messageText.trim()) return;

        const newMessage: ChatMessage = {
            id: `local-${messageIdRef.current++}`,
            role: 'user',
            content: messageText,
            timestamp: new Date(),
        };

        setMessages([...messages, newMessage]);
        setInputValue('');
        setIsTyping(true);

        // Simulate AI response
        setTimeout(() => {
            const aiResponse: ChatMessage = {
                id: `local-${messageIdRef.current++}`,
                role: 'assistant',
                content: `Based on your query about "${messageText.slice(0, 40)}...", I've analyzed the latest research papers. Here are my findings:\n\n• **Key Insight:** There's a notable gap in cross-disciplinary approaches\n• **Trending Topics:** Neural architecture search, federated learning\n• **Recommendation:** Consider exploring papers from 2023-2024 in this domain`,
                timestamp: new Date(),
            };
            setMessages((prev) => [...prev, aiResponse]);
            setIsTyping(false);
        }, 1500);
    };

    return (
        <motion.aside
            initial={{ x: 50, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            transition={{ duration: 0.4, ease: 'easeOut' }}
            className="w-80 h-full glass-panel glass-edge rounded-2xl flex flex-col overflow-hidden"
            role="complementary"
            aria-label="AI Assistant"
        >
            <div className="p-4 border-b border-white/32">
                <div className="flex items-center gap-3">
                    <motion.div
                        animate={{
                            boxShadow: isTyping
                                ? ['0 0 0 0 rgba(0,0,0,0.2)', '0 0 0 8px rgba(0,0,0,0)', '0 0 0 0 rgba(0,0,0,0.2)']
                                : '0 0 0 0 rgba(0,0,0,0)'
                        }}
                        transition={{ duration: 1.5, repeat: isTyping ? Infinity : 0 }}
                        className="w-10 h-10 rounded-2xl bg-gradient-to-br from-[#071018] via-[#18364a] to-[#43c6ac] flex items-center justify-center shadow-lg"
                    >
                        <span className="text-lg">🤖</span>
                    </motion.div>
                    <div className="flex-1">
                        <h2 className="text-sm font-semibold text-ink">SIRA Assistant</h2>
                        <p className="text-xs text-secondary flex items-center gap-1">
                            <span className={`w-2 h-2 rounded-full ${isTyping ? 'bg-amber-400 animate-pulse' : 'bg-emerald-400'}`} />
                            {isTyping ? 'Thinking...' : 'Online'}
                        </p>
                    </div>
                    <button className="p-2 rounded-xl hover:bg-white/45 transition-colors" aria-label="Settings">
                        <svg className="w-4 h-4 text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" />
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                        </svg>
                    </button>
                </div>
            </div>

            <div className="flex-1 overflow-y-auto p-4 space-y-4" role="log" aria-live="polite">
                <AnimatePresence mode="popLayout">
                    {messages.map((message) => (
                        <motion.div
                            key={message.id}
                            variants={messageVariants}
                            initial="hidden"
                            animate="visible"
                            exit="exit"
                            layout
                            className={`
                p-4 rounded-2xl text-sm leading-relaxed shadow-sm
                ${message.role === 'user'
                                    ? 'bg-gradient-to-r from-[#071018] to-[#17394a] text-paper ml-8'
                                    : 'bg-white/45 text-ink border border-white/42 mr-4'
                                }
              `}
                        >
                            <div className="whitespace-pre-wrap">{message.content}</div>
                            <span className={`text-xs mt-2 block ${message.role === 'user' ? 'text-paper/50' : 'text-secondary'}`}>
                                {message.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                            </span>
                        </motion.div>
                    ))}
                </AnimatePresence>

                <AnimatePresence>
                    {isTyping && (
                        <motion.div
                            initial={{ opacity: 0, y: 10 }}
                            animate={{ opacity: 1, y: 0 }}
                            exit={{ opacity: 0, y: -10 }}
                            className="bg-white/45 border border-white/42 p-4 rounded-2xl mr-4 flex items-center gap-2"
                        >
                            <div className="flex gap-1">
                                {[0, 1, 2].map((i) => (
                                    <motion.span
                                        key={i}
                                        className="w-2 h-2 bg-secondary/50 rounded-full"
                                        animate={{ y: [0, -4, 0] }}
                                        transition={{ duration: 0.5, repeat: Infinity, delay: i * 0.15 }}
                                    />
                                ))}
                            </div>
                            <span className="text-xs text-secondary">SIRA is analyzing...</span>
                        </motion.div>
                    )}
                </AnimatePresence>

                <div ref={messagesEndRef} />
            </div>

            <div className="px-4 py-2 border-t border-white/32">
                <div className="flex gap-2 overflow-x-auto pb-2">
                    {quickActions.map((action) => (
                        <motion.button
                            key={action.label}
                            whileHover={{ scale: 1.02 }}
                            whileTap={{ scale: 0.98 }}
                            onClick={() => handleSend(action.label)}
                            className="flex-shrink-0 px-3 py-1.5 rounded-full bg-white/36 border border-white/45 text-xs text-secondary hover:text-ink hover:border-accent/45 transition-all flex items-center gap-1.5"
                        >
                            <span>{action.icon}</span>
                            {action.label}
                        </motion.button>
                    ))}
                </div>
            </div>

            <div className="p-4 border-t border-white/32 bg-white/18">
                <div className="flex gap-2">
                    <div className="flex-1 relative">
                        <input
                            type="text"
                            value={inputValue}
                            onChange={(e) => setInputValue(e.target.value)}
                            onKeyPress={(e) => e.key === 'Enter' && handleSend()}
                            placeholder="Ask SIRA anything..."
                            disabled={isTyping}
                            className="w-full px-4 py-3 bg-white/58 border border-white/48 rounded-2xl text-sm text-ink placeholder:text-secondary focus:outline-none focus:ring-2 focus:ring-accent/30 focus:border-accent/40 transition-all disabled:opacity-50"
                            aria-label="Message input"
                        />
                    </div>
                    <motion.div whileHover={{ scale: 1.02 }} whileTap={{ scale: 0.98 }}>
                        <Button
                            onClick={() => handleSend()}
                            disabled={isTyping || !inputValue.trim()}
                            className="h-full px-4"
                        >
                            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                            </svg>
                        </Button>
                    </motion.div>
                </div>
            </div>
        </motion.aside>
    );
}

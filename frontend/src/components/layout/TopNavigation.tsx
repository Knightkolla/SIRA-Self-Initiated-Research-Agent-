import { motion } from 'framer-motion';

interface TopNavigationProps {
    onToggleSidebar?: () => void;
    onToggleAIPanel?: () => void;
}

export function TopNavigation({ onToggleSidebar, onToggleAIPanel }: TopNavigationProps) {
    return (
        <motion.header
            initial={{ y: -20, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ duration: 0.4 }}
            className="h-17 m-3 mb-2 px-4 md:px-5 flex items-center justify-between glass-panel glass-edge rounded-2xl relative z-40"
            role="banner"
            data-animate="reveal"
        >
            {/* Mobile Menu Button */}
            <motion.button
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
                onClick={onToggleSidebar}
                    className="md:hidden p-2 rounded-xl hover:bg-white/40 transition-colors"
                aria-label="Toggle sidebar menu"
            >
                <svg className="w-5 h-5 text-ink" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
                </svg>
            </motion.button>

            {/* Logo & Title */}
            <div className="flex items-center gap-3">
                <motion.div
                    whileHover={{ rotate: 180, scale: 1.1 }}
                    transition={{ duration: 0.4 }}
                    className="w-10 h-10 rounded-2xl bg-gradient-to-br from-[#06121a] via-[#17394a] to-[#43c6ac] flex items-center justify-center cursor-pointer shadow-lg"
                >
                    <span className="text-paper font-bold text-sm">S</span>
                </motion.div>
                <div className="hidden sm:block">
                    <h1 className="text-lg font-bold text-ink tracking-tight">
                        SIRA
                    </h1>
                    <p className="text-xs text-secondary -mt-0.5 hidden md:block">Self-Initiated Research Agent</p>
                </div>
            </div>

            {/* Navigation Tabs - Desktop */}
            <nav className="hidden md:flex items-center gap-1 bg-white/28 border border-white/40 rounded-2xl p-1" role="navigation" aria-label="Main navigation">
                {['Overview', 'Papers', 'Graph', 'Reports'].map((tab, index) => (
                    <motion.button
                        key={tab}
                        whileHover={{ scale: 1.02 }}
                        whileTap={{ scale: 0.98 }}
                        className={`
              px-4 py-2 rounded-xl text-sm font-medium transition-all duration-200
              ${index === 0
                                ? 'bg-primary text-paper shadow-md'
                                : 'text-ink/70 hover:bg-white/55 hover:text-ink'
                            }
            `}
                        aria-current={index === 0 ? 'page' : undefined}
                    >
                        {tab}
                    </motion.button>
                ))}
            </nav>

            {/* Right Actions */}
            <div className="flex items-center gap-2 md:gap-4">
                {/* Search Button - Mobile */}
                <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    className="p-2 rounded-xl hover:bg-white/45 transition-colors"
                    aria-label="Search"
                >
                    <svg className="w-5 h-5 text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                    </svg>
                </motion.button>

                {/* AI Panel Toggle */}
                <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    onClick={onToggleAIPanel}
                    className="hidden lg:flex p-2 rounded-xl hover:bg-white/45 transition-colors"
                    aria-label="Toggle AI assistant"
                >
                    <svg className="w-5 h-5 text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
                    </svg>
                </motion.button>

                {/* Notifications */}
                <motion.button
                    whileHover={{ scale: 1.1 }}
                    whileTap={{ scale: 0.9 }}
                    className="p-2 rounded-xl hover:bg-white/45 transition-colors relative"
                    aria-label="Notifications"
                >
                    <svg className="w-5 h-5 text-secondary" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
                    </svg>
                    <motion.span
                        initial={{ scale: 0 }}
                        animate={{ scale: 1 }}
                        transition={{ delay: 1, type: 'spring' }}
                        className="absolute top-1.5 right-1.5 w-2 h-2 bg-gradient-to-r from-red-500 to-rose-500 rounded-full ring-2 ring-white"
                    />
                </motion.button>

                {/* User Avatar */}
                <motion.button
                    whileHover={{ scale: 1.05 }}
                    className="w-9 h-9 rounded-2xl bg-white/35 border border-white/50 cursor-pointer flex items-center justify-center overflow-hidden shadow-sm"
                    aria-label="User menu"
                >
                    <span className="text-sm font-medium text-secondary">K</span>
                </motion.button>
            </div>
        </motion.header>
    );
}

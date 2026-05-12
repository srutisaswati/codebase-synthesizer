import React, { useState, useEffect } from 'react';
import { 
  Upload, 
  Play, 
  Settings, 
  LayoutDashboard, 
  FileCode, 
  ChevronRight, 
  ChevronDown, 
  MessageSquare, 
  Send, 
  Search, 
  Code2, 
  Cpu, 
  Layers,
  Terminal,
  Info,
  ArrowRight,
  Loader2,
  CheckCircle2
} from 'lucide-react';
import { motion, AnimatePresence } from 'motion/react';
import { AppState, FileNode, ProjectConfig, UnderstandingLevel, ArchitectureType } from './types';
import { MOCK_FILE_TREE } from './constants';
import { analyzeCodebase } from './services/aiService';

export default function App() {
  const [state, setState] = useState<AppState>({
    view: 'landing',
    projectConfig: {
      language: 'TypeScript',
      framework: 'React',
      architecture: 'Layered',
      level: 'Intermediate'
    },
    uploadedFiles: [],
    selectedFile: null
  });

  const [chatInput, setChatInput] = useState('');
  const [chatMessages, setChatMessages] = useState<{role: 'user' | 'ai', content: string}[]>([
    { role: 'user', content: 'Explain authentication flow' },
    { role: 'ai', content: 'Authentication uses JWT tokens stored in localStorage. The Auth.tsx component handles the login request and updates the global state.' }
  ]);

  const [processingStep, setProcessingStep] = useState(0);
  const steps = ["Parsing files...", "Generating embeddings...", "Analyzing architecture..."];

  useEffect(() => {
    if (state.view === 'processing') {
      const timer = setInterval(() => {
        setProcessingStep(prev => {
          if (prev >= steps.length - 1) {
            clearInterval(timer);
            setTimeout(() => setState(s => ({ ...s, view: 'dashboard', uploadedFiles: MOCK_FILE_TREE })), 1000);
            return prev;
          }
          return prev + 1;
        });
      }, 1500);
      return () => clearInterval(timer);
    }
  }, [state.view]);

  const handleSendMessage = async () => {
    if (!chatInput.trim()) return;
    const userMsg = chatInput;
    setChatInput('');
    setChatMessages(prev => [...prev, { role: 'user', content: userMsg }]);
    
    // Simulate AI response
    const response = await analyzeCodebase(userMsg, state.selectedFile?.summary || "General codebase overview");
    setChatMessages(prev => [...prev, { role: 'ai', content: response }]);
  };

  const renderLanding = () => (
    <div className="min-h-screen flex flex-col items-center justify-center p-6 text-center bg-bg-primary">
      <motion.div 
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="max-w-4xl"
      >
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-accent-primary/10 text-accent-primary text-xs font-bold mb-8 border border-accent-primary/20 uppercase tracking-widest">
          <Cpu size={14} />
          <span>Next-Gen Code Intelligence</span>
        </div>
        <h1 className="text-7xl md:text-9xl font-bold tracking-tighter text-text-primary mb-8 leading-[0.85]">
          Understand Any <br />
          <span className="text-accent-primary">Codebase</span>
        </h1>
        <p className="text-xl md:text-2xl text-text-secondary mb-12 leading-relaxed max-w-2xl mx-auto">
          Programmatically spin up isolated analysis for instant code execution in your AI agents and code playgrounds.
        </p>
        <div className="flex flex-col sm:flex-row gap-6 justify-center items-center">
          <button 
            onClick={() => setState(s => ({ ...s, view: 'upload' }))}
            className="btn-primary"
          >
            Upload Project
          </button>
          <button 
            onClick={() => setState(s => ({ ...s, view: 'dashboard', uploadedFiles: MOCK_FILE_TREE }))}
            className="text-text-primary font-bold flex items-center gap-2 hover:text-accent-primary transition-colors group"
          >
            Try Demo <ArrowRight size={20} className="group-hover:translate-x-1 transition-transform" />
          </button>
        </div>
      </motion.div>
    </div>
  );

  const renderUpload = () => (
    <div className="min-h-screen bg-bg-primary p-6 md:p-12">
      <div className="max-w-5xl mx-auto">
        <button 
          onClick={() => setState(s => ({ ...s, view: 'landing' }))}
          className="mb-12 text-text-tertiary hover:text-text-primary flex items-center gap-2 transition-colors uppercase text-xs font-bold tracking-widest"
        >
          <ArrowRight className="rotate-180" size={18} />
          Back to home
        </button>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-12">
          <div className="lg:col-span-2 space-y-8">
            <section className="bg-bg-secondary p-10 rounded-3xl border border-border-subtle shadow-2xl">
              <h2 className="text-2xl font-bold mb-8 flex items-center gap-3">
                <Upload size={24} className="text-accent-primary" />
                Upload Project
              </h2>
              <div 
                className="border-2 border-dashed border-border-subtle rounded-2xl p-16 flex flex-col items-center justify-center text-center hover:border-accent-primary/50 transition-all cursor-pointer bg-black/20 group"
                onClick={() => setState(s => ({ ...s, view: 'processing' }))}
              >
                <div className="w-20 h-20 bg-accent-primary/10 rounded-full flex items-center justify-center mb-6 group-hover:scale-110 transition-transform">
                  <Upload size={36} className="text-accent-primary" />
                </div>
                <p className="text-xl font-bold text-text-primary mb-2">Drag and drop ZIP or folder</p>
                <p className="text-text-tertiary">Maximum size: 500MB</p>
                <button className="mt-8 px-8 py-3 bg-white/5 border border-border-strong rounded-xl text-sm font-bold hover:bg-white/10 transition-colors">
                  Select Files
                </button>
              </div>
            </section>
          </div>

          <div className="space-y-8">
            <section className="bg-bg-secondary p-8 rounded-3xl border border-border-subtle shadow-xl">
              <h2 className="text-xl font-bold mb-6 flex items-center gap-3">
                <Settings size={20} className="text-accent-primary" />
                Configuration
              </h2>
              <div className="space-y-6">
                <div>
                  <label className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] block mb-2">Language</label>
                  <select 
                    className="w-full p-3.5 bg-black/40 border border-border-strong rounded-xl text-sm outline-none focus:border-accent-primary/50 transition-colors appearance-none"
                    value={state.projectConfig.language}
                    onChange={(e) => setState(s => ({ ...s, projectConfig: { ...s.projectConfig, language: e.target.value } }))}
                  >
                    <option>TypeScript</option>
                    <option>JavaScript</option>
                    <option>Python</option>
                    <option>Go</option>
                  </select>
                </div>
                <div>
                  <label className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] block mb-2">Framework</label>
                  <select 
                    className="w-full p-3.5 bg-black/40 border border-border-strong rounded-xl text-sm outline-none focus:border-accent-primary/50 transition-colors appearance-none"
                    value={state.projectConfig.framework}
                    onChange={(e) => setState(s => ({ ...s, projectConfig: { ...s.projectConfig, framework: e.target.value } }))}
                  >
                    <option>React</option>
                    <option>Django</option>
                    <option>Node.js</option>
                    <option>Vue</option>
                  </select>
                </div>
                <div>
                  <label className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] block mb-2">Architecture</label>
                  <select 
                    className="w-full p-3.5 bg-black/40 border border-border-strong rounded-xl text-sm outline-none focus:border-accent-primary/50 transition-colors appearance-none"
                    value={state.projectConfig.architecture}
                    onChange={(e) => setState(s => ({ ...s, projectConfig: { ...s.projectConfig, architecture: e.target.value as ArchitectureType } }))}
                  >
                    <option>Layered</option>
                    <option>Monolith</option>
                    <option>Microservices</option>
                    <option>MVC</option>
                  </select>
                </div>
                <div>
                  <label className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] block mb-2">Understanding Level</label>
                  <div className="grid grid-cols-3 gap-2">
                    {(['Beginner', 'Intermediate', 'Expert'] as UnderstandingLevel[]).map(lvl => (
                      <button
                        key={lvl}
                        onClick={() => setState(s => ({ ...s, projectConfig: { ...s.projectConfig, level: lvl } }))}
                        className={`py-2.5 text-[10px] font-bold rounded-lg border transition-all uppercase tracking-wider ${
                          state.projectConfig.level === lvl 
                            ? 'bg-accent-primary text-text-inverse border-accent-primary' 
                            : 'bg-transparent text-text-tertiary border-border-strong hover:border-border-strong'
                        }`}
                      >
                        {lvl}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </section>
          </div>
        </div>
      </div>
    </div>
  );

  const renderProcessing = () => (
    <div className="min-h-screen flex flex-col items-center justify-center p-6 bg-bg-primary">
      <div className="w-full max-w-md text-center">
        <div className="relative w-28 h-28 mx-auto mb-10">
          <div className="absolute inset-0 border-4 border-border-subtle rounded-full"></div>
          <motion.div 
            className="absolute inset-0 border-4 border-accent-primary rounded-full border-t-transparent"
            animate={{ rotate: 360 }}
            transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
          ></motion.div>
          <div className="absolute inset-0 flex items-center justify-center">
            <Cpu className="text-accent-primary" size={40} />
          </div>
        </div>
        <h2 className="text-3xl font-bold text-text-primary mb-3">Analyzing Codebase</h2>
        <p className="text-text-tertiary mb-12">Building your intelligent code playground...</p>
        
        <div className="space-y-4">
          {steps.map((step, i) => (
            <div key={i} className="flex items-center gap-4 text-left p-4 rounded-2xl bg-bg-secondary border border-border-subtle shadow-lg">
              {processingStep > i ? (
                <CheckCircle2 className="text-accent-primary" size={22} />
              ) : processingStep === i ? (
                <Loader2 className="text-accent-primary animate-spin" size={22} />
              ) : (
                <div className="w-5 h-5 rounded-full border-2 border-border-strong"></div>
              )}
              <span className={`text-sm font-bold uppercase tracking-widest ${processingStep === i ? 'text-text-primary' : 'text-text-tertiary'}`}>
                {step}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );

  const renderDashboard = () => (
    <div className="h-screen flex bg-bg-primary overflow-hidden">
      {/* Sidebar */}
      <aside className="w-72 bg-bg-primary border-r border-border-subtle flex flex-col">
        <div className="p-8 flex items-center gap-3">
          <div className="w-10 h-10 bg-accent-primary rounded-xl flex items-center justify-center shadow-[0_0_20px_rgba(212,255,89,0.2)]">
            <Code2 className="text-text-inverse" size={22} />
          </div>
          <span className="font-bold text-xl tracking-tighter text-text-primary">CodeLens AI</span>
        </div>
        
        <nav className="flex-1 px-4 space-y-2">
          <button className="w-full flex items-center gap-3 px-4 py-3 text-sm font-bold text-text-inverse bg-accent-primary rounded-xl transition-all">
            <LayoutDashboard size={20} />
            Dashboard
          </button>
          <button 
            onClick={() => setState(s => ({ ...s, view: 'upload' }))}
            className="w-full flex items-center gap-3 px-4 py-3 text-sm font-bold text-text-tertiary hover:text-text-primary hover:bg-white/5 rounded-xl transition-all"
          >
            <Upload size={20} />
            New Project
          </button>
          <button 
            onClick={() => setState(s => ({ ...s, view: 'settings' }))}
            className="w-full flex items-center gap-3 px-4 py-3 text-sm font-bold text-text-tertiary hover:text-text-primary hover:bg-white/5 rounded-xl transition-all"
          >
            <Settings size={20} />
            Settings
          </button>
        </nav>

        <div className="p-6">
          <div className="p-5 bg-bg-secondary rounded-2xl border border-border-subtle">
            <p className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-3">Active Project</p>
            <p className="text-sm font-bold text-text-primary truncate mb-3">frontend-analysis-v1</p>
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-accent-blue animate-pulse"></span>
              <span className="text-[10px] font-bold text-accent-blue uppercase tracking-wider">Analyzed</span>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col overflow-hidden">
        {/* Header */}
        <header className="h-20 bg-bg-primary border-b border-border-subtle px-8 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <div className="flex items-center gap-3 px-4 py-2 bg-bg-secondary rounded-xl border border-border-subtle">
              <Search size={18} className="text-text-tertiary" />
              <input type="text" placeholder="Search files..." className="bg-transparent text-sm font-medium outline-none w-64 text-text-primary placeholder:text-text-tertiary" />
            </div>
          </div>
          <div className="flex items-center gap-4">
            <div className="text-right">
              <p className="text-sm font-bold text-text-primary">Saswati Sruti</p>
              <p className="text-[10px] font-bold text-accent-blue uppercase tracking-widest">Pro Plan</p>
            </div>
            <div className="w-10 h-10 rounded-xl bg-bg-secondary border border-border-strong flex items-center justify-center text-accent-blue font-bold text-sm">
              SS
            </div>
          </div>
        </header>

        {/* Dashboard Grid */}
        <div className="flex-1 overflow-y-auto p-8">
          <div className="max-w-7xl mx-auto grid grid-cols-12 gap-8">
            
            {/* Summary Panel */}
            <div className="col-span-12 lg:col-span-8 space-y-8">
              <section className="bg-bg-secondary p-8 rounded-3xl border border-border-subtle shadow-xl">
                <div className="flex items-center justify-between mb-8">
                  <h2 className="text-xl font-bold flex items-center gap-3">
                    <Info size={22} className="text-accent-primary" />
                    Project Summary
                  </h2>
                  <span className="px-3 py-1 bg-accent-primary/10 text-accent-primary text-[10px] font-bold rounded-lg border border-accent-primary/20 uppercase tracking-widest">
                    {state.projectConfig.level} Mode
                  </span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-10">
                  <div className="space-y-6">
                    <div>
                      <h3 className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-2">Architecture</h3>
                      <p className="text-sm text-text-secondary leading-relaxed">
                        The project follows a <strong className="text-text-primary">{state.projectConfig.architecture}</strong> architecture using <strong className="text-text-primary">{state.projectConfig.framework}</strong>. 
                        It separates concerns between UI components, business logic services, and data models.
                      </p>
                    </div>
                    <div>
                      <h3 className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-3">Key Components</h3>
                      <div className="flex flex-wrap gap-2">
                        <span className="px-3 py-1.5 bg-black/40 text-text-secondary text-[10px] font-bold rounded-lg border border-border-subtle uppercase tracking-wider">Auth Service</span>
                        <span className="px-3 py-1.5 bg-black/40 text-text-secondary text-[10px] font-bold rounded-lg border border-border-subtle uppercase tracking-wider">API Gateway</span>
                        <span className="px-3 py-1.5 bg-black/40 text-text-secondary text-[10px] font-bold rounded-lg border border-border-subtle uppercase tracking-wider">State Manager</span>
                      </div>
                    </div>
                  </div>
                  <div className="bg-black/20 p-6 rounded-2xl border border-border-subtle">
                    <h3 className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-4">Tech Stack</h3>
                    <div className="space-y-4">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-text-tertiary uppercase tracking-wider">Language</span>
                        <span className="text-xs font-bold text-text-primary">{state.projectConfig.language}</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-text-tertiary uppercase tracking-wider">Framework</span>
                        <span className="text-xs font-bold text-text-primary">{state.projectConfig.framework}</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold text-text-tertiary uppercase tracking-wider">Total Files</span>
                        <span className="text-xs font-bold text-accent-primary">42</span>
                      </div>
                    </div>
                  </div>
                </div>
              </section>

              {/* File Details / Analyzer */}
              <AnimatePresence mode="wait">
                {state.selectedFile ? (
                  <motion.section 
                    key={state.selectedFile.name}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -10 }}
                    className="bg-bg-secondary p-8 rounded-3xl border border-border-subtle shadow-xl"
                  >
                    <div className="flex items-center justify-between mb-8">
                      <h2 className="text-xl font-bold flex items-center gap-3">
                        <FileCode size={22} className="text-accent-primary" />
                        {state.selectedFile.name}
                      </h2>
                      <button className="px-5 py-2.5 bg-accent-primary text-text-inverse text-xs font-bold rounded-xl hover:bg-accent-hover transition-all flex items-center gap-2">
                        <Cpu size={16} />
                        Explain This File
                      </button>
                    </div>
                    
                    <div className="space-y-8">
                      <div>
                        <h3 className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-3">Summary</h3>
                        <p className="text-sm text-text-secondary leading-relaxed">{state.selectedFile.summary}</p>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-10">
                        <div>
                          <h3 className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-4">Functions</h3>
                          <div className="space-y-2.5">
                            {state.selectedFile.functions?.map(fn => (
                              <div key={fn} className="p-3 bg-black/20 rounded-xl border border-border-subtle flex items-center justify-between group cursor-pointer hover:border-accent-primary/30 transition-all">
                                <span className="text-xs font-mono text-accent-primary">{fn}</span>
                                <ChevronRight size={16} className="text-text-tertiary group-hover:text-accent-primary transition-colors" />
                              </div>
                            ))}
                          </div>
                        </div>
                        <div>
                          <h3 className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] mb-4">Dependencies</h3>
                          <div className="flex flex-wrap gap-2">
                            {state.selectedFile.dependencies?.map(dep => (
                              <span key={dep} className="px-3 py-1.5 bg-black/40 text-text-secondary text-[10px] font-bold rounded-lg border border-border-subtle uppercase tracking-wider">
                                {dep}
                              </span>
                            ))}
                          </div>
                        </div>
                      </div>
                    </div>
                  </motion.section>
                ) : (
                  <div className="h-64 flex flex-col items-center justify-center border-2 border-dashed border-border-subtle rounded-3xl text-text-tertiary bg-black/10">
                    <FileCode size={48} className="mb-4 opacity-50" />
                    <p className="text-sm font-bold uppercase tracking-[0.2em]">Select a file to begin analysis</p>
                  </div>
                )}
              </AnimatePresence>
            </div>

            {/* Sidebar Right: File Explorer & Chat */}
            <div className="col-span-12 lg:col-span-4 space-y-8">
              {/* File Explorer */}
              <section className="bg-bg-secondary rounded-3xl border border-border-subtle shadow-xl overflow-hidden">
                <div className="p-5 border-b border-border-subtle bg-black/20">
                  <h2 className="text-sm font-bold flex items-center gap-3 uppercase tracking-widest">
                    <Layers size={18} className="text-accent-primary" />
                    File Explorer
                  </h2>
                </div>
                <div className="p-4 max-h-[350px] overflow-y-auto">
                  <FileTree 
                    nodes={state.uploadedFiles} 
                    onSelect={(file) => setState(s => ({ ...s, selectedFile: file }))}
                    selectedFile={state.selectedFile}
                  />
                </div>
              </section>

              {/* Chat Interface */}
              <section className="bg-bg-secondary rounded-3xl border border-border-subtle shadow-xl flex flex-col h-[450px]">
                <div className="p-5 border-b border-border-subtle bg-black/20">
                  <h2 className="text-sm font-bold flex items-center gap-3 uppercase tracking-widest">
                    <MessageSquare size={18} className="text-accent-primary" />
                    AI Assistant
                  </h2>
                </div>
                <div className="flex-1 overflow-y-auto p-6 space-y-5">
                  {chatMessages.map((msg, i) => (
                    <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                      <div className={`max-w-[90%] p-4 rounded-2xl text-sm font-medium leading-relaxed ${
                        msg.role === 'user' 
                          ? 'bg-accent-primary text-text-inverse rounded-tr-none' 
                          : 'bg-black/40 text-text-secondary border border-border-subtle rounded-tl-none'
                      }`}>
                        {msg.content}
                      </div>
                    </div>
                  ))}
                </div>
                <div className="p-5 border-t border-border-subtle">
                  <div className="relative">
                    <input 
                      type="text" 
                      placeholder="Ask about the code..."
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      onKeyPress={(e) => e.key === 'Enter' && handleSendMessage()}
                      className="w-full pl-5 pr-14 py-4 bg-black/40 border border-border-strong rounded-2xl text-sm font-medium outline-none focus:border-accent-primary/50 transition-all text-text-primary placeholder:text-text-tertiary"
                    />
                    <button 
                      onClick={handleSendMessage}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 w-10 h-10 bg-accent-primary text-text-inverse rounded-xl flex items-center justify-center hover:bg-accent-hover transition-all shadow-[0_0_15px_rgba(212,255,89,0.3)]"
                    >
                      <Send size={18} />
                    </button>
                  </div>
                </div>
              </section>
            </div>
          </div>
        </div>
      </main>
    </div>
  );

  const renderSettings = () => (
    <div className="min-h-screen bg-bg-primary p-6 md:p-12">
      <div className="max-w-2xl mx-auto">
        <button 
          onClick={() => setState(s => ({ ...s, view: 'dashboard' }))}
          className="mb-12 text-text-tertiary hover:text-text-primary flex items-center gap-2 transition-colors uppercase text-xs font-bold tracking-widest"
        >
          <ArrowRight className="rotate-180" size={18} />
          Back to dashboard
        </button>

        <section className="bg-bg-secondary p-10 rounded-3xl border border-border-subtle shadow-2xl">
          <h2 className="text-3xl font-bold mb-10 flex items-center gap-4">
            <Settings size={32} className="text-accent-primary" />
            User Settings
          </h2>
          
          <div className="space-y-10">
            <div>
              <h3 className="text-xs font-bold text-text-tertiary uppercase tracking-[0.2em] mb-6">Analysis Preferences</h3>
              <div className="space-y-6">
                <div>
                  <label className="text-[10px] font-bold text-text-tertiary uppercase tracking-[0.2em] block mb-4">Default Understanding Level</label>
                  <div className="grid grid-cols-3 gap-3">
                    {(['Beginner', 'Intermediate', 'Expert'] as UnderstandingLevel[]).map(lvl => (
                      <button
                        key={lvl}
                        onClick={() => setState(s => ({ ...s, projectConfig: { ...s.projectConfig, level: lvl } }))}
                        className={`py-4 text-xs font-bold rounded-xl border transition-all uppercase tracking-widest ${
                          state.projectConfig.level === lvl 
                            ? 'bg-accent-primary text-text-inverse border-accent-primary shadow-[0_0_20px_rgba(212,255,89,0.2)]' 
                            : 'bg-transparent text-text-tertiary border-border-strong hover:border-border-strong'
                        }`}
                      >
                        {lvl}
                      </button>
                    ))}
                  </div>
                  <p className="mt-4 text-[10px] font-bold text-text-tertiary uppercase tracking-wider">This affects how the AI explains code logic and architecture.</p>
                </div>
              </div>
            </div>

            <div className="pt-10 border-t border-border-subtle">
              <h3 className="text-xs font-bold text-text-tertiary uppercase tracking-[0.2em] mb-6">Account</h3>
              <div className="p-6 bg-black/20 rounded-2xl border border-border-subtle flex items-center justify-between">
                <div className="flex items-center gap-4">
                  <div className="w-12 h-12 rounded-xl bg-bg-secondary border border-border-strong flex items-center justify-center text-accent-primary font-bold text-lg">
                    SS
                  </div>
                  <div>
                    <p className="text-sm font-bold text-text-primary">Saswati Sruti</p>
                    <p className="text-xs font-bold text-text-tertiary">saswatisruti@gmail.com</p>
                  </div>
                </div>
                <button className="text-xs font-bold text-red-500 hover:text-red-400 uppercase tracking-widest">Sign Out</button>
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  );

  return (
    <div className="font-sans text-text-primary">
      {state.view === 'landing' && renderLanding()}
      {state.view === 'upload' && renderUpload()}
      {state.view === 'processing' && renderProcessing()}
      {state.view === 'dashboard' && renderDashboard()}
      {state.view === 'settings' && renderSettings()}
    </div>
  );
}

function FileTree({ nodes, onSelect, selectedFile, depth = 0 }: { nodes: FileNode[], onSelect: (node: FileNode) => void, selectedFile: FileNode | null, depth?: number }) {
  return (
    <div className="space-y-0.5">
      {nodes.map((node, i) => (
        <React.Fragment key={`${node.name}-${i}`}>
          <FileTreeNode node={node} onSelect={onSelect} selectedFile={selectedFile} depth={depth} />
        </React.Fragment>
      ))}
    </div>
  );
}

function FileTreeNode({ node, onSelect, selectedFile, depth }: { node: FileNode, onSelect: (node: FileNode) => void, selectedFile: FileNode | null, depth: number }) {
  const [isOpen, setIsOpen] = useState(depth === 0);
  const isSelected = selectedFile?.name === node.name;

  if (node.type === 'folder') {
    return (
      <div>
        <button 
          onClick={() => setIsOpen(!isOpen)}
          className="w-full flex items-center gap-2 px-2 py-2 text-xs font-bold text-text-tertiary hover:text-text-primary hover:bg-white/5 rounded-lg transition-all"
          style={{ paddingLeft: `${depth * 12 + 8}px` }}
        >
          {isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
          <Layers size={14} className="text-accent-blue" />
          <span className="uppercase tracking-widest">{node.name}</span>
        </button>
        {isOpen && node.children && (
          <FileTree nodes={node.children} onSelect={onSelect} selectedFile={selectedFile} depth={depth + 1} />
        )}
      </div>
    );
  }

  return (
    <button 
      onClick={() => onSelect(node)}
      className={`w-full flex items-center gap-2 px-2 py-2 text-xs rounded-lg transition-all ${
        isSelected 
          ? 'bg-accent-primary/10 text-accent-primary font-bold border border-accent-primary/20' 
          : 'text-text-tertiary hover:text-text-primary hover:bg-white/5 border border-transparent'
      }`}
      style={{ paddingLeft: `${depth * 12 + 22}px` }}
    >
      <FileCode size={14} className={isSelected ? 'text-accent-primary' : 'text-text-tertiary'} />
      <span className="truncate">{node.name}</span>
    </button>
  );
}

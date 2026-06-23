import React, { useState, useEffect } from 'react';
import { Moon, Sun, Sparkles } from 'lucide-react';

export default function Header() {
  const [isDark, setIsDark] = useState(true);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', isDark);
  }, [isDark]);

  return (
    <header className="flex items-center justify-between h-16 px-5 bg-[#0f1729] border-b border-slate-800 shrink-0">
      {/* Left: logo + title */}
      <div className="flex items-center gap-2.5">
        <div className="flex items-center justify-center w-8 h-8 rounded-lg bg-blue-600">
          <Sparkles size={16} className="text-white" />
        </div>
        <div className="flex items-baseline gap-2">
          <span className="text-[15px] font-semibold text-slate-100 tracking-tight">DocChat</span>
          <span className="hidden sm:inline text-[11px] text-slate-500 font-medium">AI document assistant</span>
        </div>
      </div>

      {/* Right: theme toggle */}
      <button
        onClick={() => setIsDark((prev) => !prev)}
        aria-label={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
        className="relative flex items-center w-[52px] h-[28px] rounded-full bg-slate-800 border border-slate-700 transition-colors hover:border-slate-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500"
      >
        <span
          className={`absolute top-[2px] left-[2px] flex items-center justify-center w-[22px] h-[22px] rounded-full bg-slate-100 shadow transition-transform duration-200 ${
            isDark ? 'translate-x-[24px]' : 'translate-x-0'
          }`}
        >
          {isDark ? (
            <Moon size={12} className="text-slate-700" />
          ) : (
            <Sun size={12} className="text-amber-500" />
          )}
        </span>
      </button>
    </header>
  );
}

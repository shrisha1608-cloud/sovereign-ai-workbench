'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { Activity, BarChart3, Bot, ClipboardCheck, ClipboardList, Cpu, Eye, FileText, LayoutDashboard, LockKeyhole, LogOut, Menu, Search, SearchCheck, Settings, ShieldCheck, Wrench, X } from 'lucide-react';
import SessionGuard from '@/components/SessionGuard';
import { apiFetch, clearSession, getUser, SESSION_EVENT, SessionUser } from '@/utils/session';

const LINKS = [
  { label: 'Dashboard', href: '/', icon: LayoutDashboard },
  { label: 'AI workbench', href: '/workbench', icon: Bot },
  { label: 'Documents', href: '/documents', icon: FileText },
  { label: 'Search', href: '/knowledge-base', icon: Search },
  { label: 'Machines', href: '/machines', icon: Wrench },
  { label: 'Work', href: '/work', icon: ClipboardList },
  { label: 'Picture inspection', href: '/inspection', icon: Eye },
  { label: 'Sensor data', href: '/data-analysis', icon: BarChart3 },
  { label: 'Investigations', href: '/investigation', icon: SearchCheck },
  { label: 'Models', href: '/models', icon: Cpu },
  { label: 'System health', href: '/system-health', icon: Activity },
  { label: 'Security', href: '/security', icon: LockKeyhole, admin: true },
  { label: 'Audit trail', href: '/audit-logs', icon: ClipboardCheck, admin: true },
  { label: 'Settings', href: '/settings', icon: Settings, admin: true },
];

export default function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<SessionUser | null>(null);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const load = () => setUser(getUser());
    load();
    window.addEventListener('storage', load);
    window.addEventListener(SESSION_EVENT, load);
    return () => {
      window.removeEventListener('storage', load);
      window.removeEventListener(SESSION_EVENT, load);
    };
  }, []);

  const signOut = () => {
    apiFetch('/api/auth/logout', { method: 'POST' }).catch(() => undefined); // audit entry only
    clearSession();
    router.push('/login');
  };

  if (pathname === '/login') return <main className="mx-auto w-full max-w-md px-4 py-8">{children}</main>;

  return (
    <div onKeyDown={(e) => { if (e.key === 'Escape') setMenuOpen(false); }}>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:p-3">Skip to content</a>
      <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-slate-200 bg-white px-4">
        <button className="btn btn-secondary px-2 md:hidden" aria-expanded={menuOpen} aria-controls="menu" onClick={() => setMenuOpen(!menuOpen)}>
          {menuOpen ? <X className="h-5 w-5" aria-hidden="true" /> : <Menu className="h-5 w-5" aria-hidden="true" />}
          <span className="sr-only">Menu</span>
        </button>
        <Link href="/" className="flex min-w-0 items-center gap-2 font-bold text-navy">
          <ShieldCheck className="h-6 w-6 shrink-0" aria-hidden="true" /><span className="truncate">Sovereign AI Workbench</span>
        </Link>
        {user && (
          <div className="ml-auto flex min-w-0 items-center gap-3">
            <div className="hidden min-w-0 text-right text-xs sm:block">
              <div className="truncate font-semibold text-navy">{user.full_name}</div>
              <div className="truncate text-slate-600">{user.role}, {user.department}</div>
            </div>
            <button className="btn btn-secondary px-3" onClick={signOut}><LogOut className="h-4 w-4" aria-hidden="true" /><span className="sr-only sm:not-sr-only">Sign out</span></button>
          </div>
        )}
      </header>
      <div className="flex">
        <nav id="menu" aria-label="Main" className={`${menuOpen ? 'block' : 'hidden'} fixed inset-x-0 bottom-0 top-16 z-20 overflow-y-auto border-r border-slate-200 bg-white p-3 md:sticky md:top-16 md:block md:h-[calc(100vh-4rem)] md:w-56 md:shrink-0`}>
          <ul className="space-y-0.5">
            {LINKS.filter((l) => !l.admin || user?.role === 'ADMIN').map(({ label, href, icon: Icon }) => {
              const active = pathname === href || (href !== '/' && pathname.startsWith(href));
              return (
                <li key={href}>
                  <Link href={href} aria-current={active ? 'page' : undefined} onClick={() => setMenuOpen(false)}
                    className={`flex min-h-[40px] items-center gap-3 rounded-lg px-3 text-sm font-medium ${active ? 'bg-blue-50 text-blue-800' : 'text-slate-700 hover:bg-slate-100'}`}>
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />{label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
        <main id="main" tabIndex={-1} className="min-w-0 flex-1 p-4 outline-none sm:p-6">
          <div className="mx-auto max-w-6xl space-y-5"><SessionGuard>{children}</SessionGuard></div>
        </main>
      </div>
    </div>
  );
}

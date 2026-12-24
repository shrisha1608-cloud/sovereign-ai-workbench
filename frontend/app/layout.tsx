import React from 'react';
import './globals.css';
import Shell from '@/components/Shell';

export const metadata = {
  title: 'Sovereign AI Workbench',
  description: 'On-premise document search, AI answers and machine records.',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body><Shell>{children}</Shell></body></html>;
}

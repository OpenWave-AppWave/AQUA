import type { Metadata } from 'next';
import { Inter, JetBrains_Mono } from 'next/font/google';
import { NotFoundView, notFoundTitle } from '@/components/not-found-view';
import { i18n } from '@/lib/i18n';
import './global.css';

const inter = Inter({ subsets: ['latin', 'latin-ext'], variable: '--font-inter', display: 'swap' });
const mono = JetBrains_Mono({ subsets: ['latin', 'latin-ext'], variable: '--font-mono-face', display: 'swap' });

/** This page has no theme provider, so it reads the stored choice itself before the first paint. */
const themeScript = `try{var t=localStorage.getItem('theme');if(t==='light'||(t==='system'&&matchMedia('(prefers-color-scheme: light)').matches)){var d=document.documentElement;d.classList.replace('dark','light');d.style.colorScheme='light'}}catch(e){}`;

export const metadata: Metadata = {
  title: notFoundTitle(i18n.defaultLanguage),
  robots: { index: false },
};

/** For addresses that match no route at all. It has no language, so it uses the default one. */
export default function GlobalNotFound() {
  return (
    <html
      lang={i18n.defaultLanguage}
      className={`dark ${inter.variable} ${mono.variable}`}
      style={{ colorScheme: 'dark' }}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="flex min-h-screen flex-col bg-aq-base font-sans">
        <main className="flex flex-1 flex-col">
          <NotFoundView lang={i18n.defaultLanguage} />
        </main>
      </body>
    </html>
  );
}

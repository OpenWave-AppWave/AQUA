import { notFound } from 'next/navigation';

/** Sends unknown addresses inside a language to that language's not-found page, not the English global one. */
export default function UnknownPage(): never {
  notFound();
}

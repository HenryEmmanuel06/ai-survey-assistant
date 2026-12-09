import Link from "next/link";
import { Bot } from "lucide-react";

export default function Home() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 p-8">
      <Bot className="h-12 w-12 text-primary" />
      <h1 className="text-3xl font-bold">AI Survey Assistant</h1>
      <p className="max-w-md text-center text-muted-foreground">
        Track studies, manage earnings, and run AI-powered automated tests against
        authorized mock survey environments.
      </p>
      <div className="flex gap-3">
        <Link href="/login" className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground">
          Sign in
        </Link>
        <Link href="/register" className="rounded-md border px-4 py-2 text-sm">
          Create account
        </Link>
      </div>
    </main>
  );
}

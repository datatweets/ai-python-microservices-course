# Using Claude Code in class

> **In short:** Claude Code is your tutor, not your typist. Ask it *why*. Type the **Build** nuggets yourself.
> **Time to read:** 3 min

## Why this matters

You'll use an AI assistant at work. Two skills matter most: asking good questions, and checking the answers you get. This week you practice both while building a real service.

If your organization has approved Claude Code, sign in to it in the Dev Container window: its VS Code extension comes with the Dev Container. Open the course repo at its root so Claude can read `CLAUDE.md`. That file asks it to use your day's `BUILD-PATH.md`, give hints for **Build** steps, and explain the code for **Paste and explain** steps. You can follow the written hints and checks on your own.

## Four good ways to ask

| You want to | Ask like this |
| --- | --- |
| **Understand an idea** | "Explain `asyncio.gather` with a C# comparison. Don't write my code." |
| **Get unstuck** | "I'm on nugget 1.3.3. Give me one hint." |
| **Read an error** | "Explain this error in plain English, then tell me which line to look at." (paste the last 20 lines) |
| **Check your work** | "Review my `compute_priority`. Is anything not Pythonic? Don't rewrite it." |

After you paste an answer the trainer shared, ask: "Explain this code line by line, in plain English." Then answer the nugget's **Explain it back** question in your own words.

## The rules

1. **Type the Build nuggets yourself.** The point is that your hands learn the shapes.
2. **Understand before you paste.** If you can't explain a line, ask about that line.
3. **Tests stay as they are.** Never ask Claude to change a test so it passes.
4. **Use recorded answers.** A live model demonstration is optional and led by the trainer.
5. **Stuck for 10 minutes on one nugget?** Ask the trainer for the answer, paste it, explain it back, and move on. Claude gives hints, not the answer.

## Watch out

- **A confident answer can still be wrong.** Run the nugget's check command. The test decides, not the chat.
- **Claude may "help" with the next TODO too.** Stop it. One nugget at a time.
- **Long answers hide the idea.** Ask for "the shortest version, with plain comments".

**Next:** open your class's `BUILD-PATH.md` and start at its first nugget.

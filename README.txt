Atlas frontend runtime fix

Problem: ReferenceError: BookOpen is not defined in App.tsx line 176.
Fix: import BookOpen from lucide-react alongside other icons.

1. Copy frontend/src/App.tsx into C:\1.malak\aitask\frontend\src\App.tsx (replace existing file).
2. In VS Code frontend terminal run: npm run build
3. Then run: npm run dev (if Vite isn't running already)
4. Refresh browser with Ctrl+Shift+R.

No backend, model, or database changes required.

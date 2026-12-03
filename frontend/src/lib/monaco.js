// Bundle Monaco locally (no CDN) so the editor works offline.
import { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor'
import EditorWorker from 'monaco-editor/editor/editor.worker?worker'
import TsWorker from 'monaco-editor/language/typescript/ts.worker?worker'

// Bundle workers through Vite (the package export map exposes esm/vs/* as monaco-editor/*).
self.MonacoEnvironment = {
  getWorker(_, label) {
    if (label === 'typescript' || label === 'javascript') return new TsWorker()
    return new EditorWorker()
  },
}

monaco.editor.defineTheme('codementor-dark', {
  base: 'vs-dark',
  inherit: true,
  rules: [],
  colors: {
    'editor.background': '#0b0f15',
    'editor.lineHighlightBackground': '#141a24',
    'editorLineNumber.foreground': '#3c4658',
    'editorLineNumber.activeForeground': '#9aa4b5',
    'editorGutter.background': '#0b0f15',
    'editor.selectionBackground': '#264f78',
  },
})

loader.config({ monaco })

export default monaco

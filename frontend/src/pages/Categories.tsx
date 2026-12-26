import { Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import CategoryCard from '../components/dashboard/CategoryCard'
import SaveBar from '../components/SaveBar'
import { useShell } from '../context/shell'

export default function Categories() {
  const { data, categoryEditor: editor } = useShell()
  const { items, loaded, failed, hasChanges, saving, load } = editor
  const [openKey, setOpenKey] = useState('')

  // Unsaved edits are kept while visiting other pages, so load only once
  useEffect(() => {
    if (!loaded) void load()
  }, [loaded, load])

  return (
    <div className="page page--narrow">
      <title>Categories — Spendly</title>
      <header className="page-header">
        <div>
          <h1>Categories</h1>
          <p>If a payment matches more than one category, the higher one is used.</p>
        </div>
        <button type="button" className="btn" disabled={!loaded || saving} onClick={() => setOpenKey(editor.add())}>
          <Plus size={16} aria-hidden />
          Add category
        </button>
      </header>

      {loaded ? (
        <>
          <ul className="card">
            {items.map((category) => (
              <CategoryCard
                key={category.key}
                category={category}
                editor={editor}
                transactions={data.transactions}
                open={openKey === category.key}
                onToggle={() => setOpenKey(openKey === category.key ? '' : category.key)}
              />
            ))}
          </ul>
          <SaveBar
            label="Category list changes"
            message={hasChanges ? 'You have unsaved changes.' : 'Edit your categories, then save them together.'}
            hasChanges={hasChanges}
            saving={saving}
            onDiscard={editor.discard}
            onSave={editor.save}
          />
        </>
      ) : failed ? (
        <div className="card empty">
          <h2>We couldn’t load your categories</h2>
          <button type="button" className="btn btn--primary" onClick={load}>
            Try again
          </button>
        </div>
      ) : (
        <div className="skeleton skeleton--hero" role="status" aria-label="Loading" />
      )}
    </div>
  )
}

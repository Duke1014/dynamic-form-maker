import { useState } from 'react'
import axios from 'axios'
import './App.css'
import UserForm from './pages/UserForm'
import LoginScreen from './pages/AdminLoginScreen'

function App() {
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [message, setMessage] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [userEmail, setUserEmail] = useState<string | null>(null)

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setMessage('')
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0])
    }
  }

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!file) {
      setMessage('Please select a file to upload.')
      return
    }
    setUploading(true)
    setMessage('')
    try {
      const form = new FormData()
      form.append('file', file)
      const res = await axios.post('http://localhost:8000/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
      if (res.data.status === 'ok') {
        setMessage(`Uploaded ${res.data.filename}`)
      } else {
        setMessage('Upload completed.')
      }
    } catch (err: any) {
      setMessage(`Upload failed: ${err?.response?.data?.detail || err.message}`)
    } finally {
      setUploading(false)
    }
  }

  const isUserPath = typeof window !== 'undefined' && (window.location.pathname === '/user' || new URLSearchParams(window.location.search).get('user') === 'true')

  if (isUserPath) {
    return <UserForm />
  }

  if (!userEmail) {
    return <LoginScreen onLogin={setUserEmail} />;
  }

  return (
    <div className="container mx-auto p-6">
      <h1 className="text-2xl font-bold mb-4">Dynamic Form Admin</h1>

      <div className="mb-4">
        <a href="/user" className="text-blue-600 underline">Open user form (public)</a>
      </div>

      <div className="mb-6 p-4 border rounded">
        <h2 className="font-semibold mb-2">Upload questions spreadsheet</h2>
        <form onSubmit={handleUpload} className="space-y-2">
          <input type="file" accept=".csv,.xlsx,.xls" onChange={handleFileChange} />
          <div>
            <button disabled={uploading} className="px-4 py-2 bg-indigo-600 text-white rounded">
              {uploading ? 'Uploading...' : 'Upload'}
            </button>
          </div>
        </form>
        {message && <div className="mt-2 text-sm">{message}</div>}
      </div>

      <div className="mb-6 p-4 border rounded">
        <h2 className="font-semibold mb-2">User-facing form</h2>
        <p className="text-sm mb-2">Enter an email to fetch that user's questions and answer them.</p>
        <button onClick={() => setShowForm(s => !s)} className="px-4 py-2 bg-green-600 text-white rounded">
          {showForm ? 'Hide Form' : 'Open Form'}
        </button>
        {showForm && <div className="mt-4"><UserForm /></div>}
      </div>
    </div>
  )
}

export default App

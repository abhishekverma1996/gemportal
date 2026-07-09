import React, { useEffect, useState } from 'react';
import { Send, Paperclip } from 'lucide-react';

interface Message {
  id: string;
  type: 'user' | 'system' | 'loading';
  content: string | JSX.Element;
}

const KeywordFinder: React.FC = () => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputText, setInputText] = useState('');
  const [fileName, setFileName] = useState<string | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  /* Initial intro message (NO scroll logic here) */
  useEffect(() => {
    setMessages([
      {
        id: 'intro',
        type: 'system',
        content: (
          <div className="space-y-3">
            <p>
              I help you extract <b>GeM-ready keywords</b> from your business
              content to optimize your bidding strategy.
            </p>

            <div>
              <p className="font-medium text-sm mb-1">You can provide:</p>
              <ul className="list-disc pl-5 text-sm space-y-1">
                <li>Company profile text</li>
                <li>Website content (copy-paste)</li>
                <li>Product brochure / BOQ text</li>
              </ul>
            </div>

            <div>
              <p className="font-medium text-sm mb-1">I will extract:</p>
              <ul className="list-disc pl-5 text-sm space-y-1">
                <li>✅ GeM-ready keywords</li>
                <li>✅ Single-word searchable terms</li>
                <li>✅ Business-relevant categories</li>
              </ul>
            </div>

            <p className="text-xs text-muted-foreground">
              Our AI Keyword Finder uses advanced algorithms to extract relevant keywords from your content.
            </p>
          </div>
        ),
      },
    ]);
  }, []);

  /* Analyze text or file */
  const handleAnalyze = async () => {
    if ((!inputText.trim() && !selectedFile) || isLoading) return;

    const userContent = selectedFile ? `📄 Uploaded file: ${fileName}` : inputText.trim();
    
    if (!selectedFile) {
      setInputText('');
    } else {
      setSelectedFile(null);
      setFileName(null);
    }
    
    setIsLoading(true);

    setMessages((prev) => [
      ...prev,
      { id: Date.now().toString(), type: 'user', content: userContent },
      {
        id: 'loading',
        type: 'loading',
        content: '🧠 Analyzing & extracting GeM keywords…',
      },
    ]);

    try {
      const token = localStorage.getItem('token');
      let res;
      
      if (selectedFile) {
        // Handle file upload
        const formData = new FormData();
        formData.append('file', selectedFile);
        
        res = await fetch('/api/keyword-extract-file', {
          method: 'POST',
          headers: { 
            'Authorization': `Bearer ${token}`
          },
          body: formData,
        });
      } else {
        // Handle text input
        res = await fetch('/api/keyword-extract', {
          method: 'POST',
          headers: { 
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`
          },
          body: JSON.stringify({ text: inputText.trim() }),
        });
      }

      const data = await res.json();

      setMessages((prev) => prev.filter((m) => m.id !== 'loading'));

      setMessages((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          type: 'system',
          content: (
            <div>
              <h4 className="font-semibold mb-2">🔑 Suggested GeM Keywords</h4>

              {data?.keywords?.length ? (
                <div className="flex flex-wrap gap-2">
                  {data.keywords.slice(0, 10).map((kw: string, i: number) => (  // Limit to 10 keywords
                    <span
                      key={i}
                      className="px-3 py-1 rounded-full text-sm bg-primary/5 text-primary border border-primary/10"
                    >
                      {kw}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="text-muted-foreground">
                  No GeM-ready keywords found. Please provide more detailed content.
                </p>
              )}
              
              {data?.keywords?.length > 10 && (
                <div className="mt-2 text-xs text-muted-foreground">
                  <p>Showing first 10 of {data.keywords.length} keywords</p>
                </div>
              )}
              
              {data?.ignored?.length > 0 && (
                <div className="mt-3 text-xs text-muted-foreground">
                  <p>Ignored terms: {data.ignored.join(', ')}</p>
                </div>
              )}
            </div>
          ),
        },
      ]);
    } catch (error) {
      console.error('Error analyzing content:', error);
      setMessages((prev) => prev.filter((m) => m.id !== 'loading'));
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now().toString(),
          type: 'system',
          content: (
            <div className="text-red-500">
              <p>❌ Error analyzing content. Please try again.</p>
            </div>
          ),
        },
      ]);
    } finally {
      setIsLoading(false);
    }
  };

  /* File upload */
  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setSelectedFile(file);
      setFileName(file.name);
      setInputText(''); // Clear text input when file is selected
    }
    e.target.value = '';
  };

  return (
    <div className="w-full max-w-6xl mx-auto p-4 md:p-6 space-y-6">
      {/* Page Header – SAME pattern as Dashboard / All Bids */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Keyword Finder</h1>
          <p className="page-subtitle">Refined keywords for GeM bidding</p>
        </div>
      </div>

      {/* Messages */}
      <div className="bg-white border rounded-lg p-4 space-y-4 max-w-4xl">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex ${
              msg.type === 'user' ? 'justify-end' : 'justify-start'
            }`}
          >
            <div
              className={`rounded-lg p-4 text-sm max-w-3xl ${
                msg.type === 'user'
                  ? 'bg-primary text-primary-foreground'
                  : msg.type === 'loading'
                  ? 'bg-muted'
                  : 'bg-secondary'
              }`}
            >
              {msg.content}
            </div>
          </div>
        ))}
      </div>

      {/* Input */}
      <div className="bg-white border rounded-lg p-4 max-w-4xl">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleAnalyze();
          }}
          className="flex gap-2"
        >
          <div className="flex-1">
            <textarea
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              rows={3}
              placeholder={selectedFile 
                ? "File selected - click send to analyze" 
                : "Describe your business or paste brochure / BOQ text…"
              }
              disabled={!!selectedFile}
              className={`w-full p-3 border rounded-lg resize-none focus:ring-2 focus:ring-blue-500 ${selectedFile ? 'bg-gray-100 text-gray-500' : ''}`}
            />

            {fileName && (
              <div className="mt-1 text-xs text-muted-foreground flex items-center gap-1">
                <Paperclip className="w-4 h-4" />
                {fileName}
                {selectedFile && (
                  <button 
                    type="button"
                    onClick={() => {
                      setSelectedFile(null);
                      setFileName(null);
                    }}
                    className="ml-2 text-red-500 hover:text-red-700 text-xs"
                  >
                    ✕
                  </button>
                )}
              </div>
            )}
          </div>

          <label className="p-3 bg-secondary rounded-lg cursor-pointer hover:bg-secondary/80">
            <Paperclip className="w-5 h-5" />
            <input type="file" className="hidden" onChange={handleFileUpload} />
          </label>

          <button
            type="submit"
            disabled={isLoading || (!inputText.trim() && !selectedFile)}
            className="p-3 bg-primary text-primary-foreground rounded-lg disabled:opacity-50 hover:bg-primary/90"
          >
            <Send className="w-5 h-5" />
          </button>
        </form>
      </div>
    </div>
  );
};

export default KeywordFinder;

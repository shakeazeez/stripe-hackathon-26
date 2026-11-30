/** Network-required fallback for the public PWA shell. */
export default function OfflinePage() {
  return <main id="main-content" className="section"><div className="shell"><p className="eyebrow">You are offline</p><h1 className="section-heading">Reconnect to use TutorMatch.</h1><p>Private profiles, papers, PDFs and payment status are never cached on this device. Once your connection returns, try the page again.</p></div></main>;
}

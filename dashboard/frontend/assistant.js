/**
 * Cinema Analytics - Gemini AI Assistant Drawer Logic
 */

(function () {
  'use strict';

  const TOOL_LABELS = {
    get_stats_summary: 'Stats Summary',
    search_movies: 'Movie Search',
    run_readonly_sql: 'SQL Query'
  };

  const state = {
    isOpen: false,
    isSending: false,
    configured: true,
    model: 'gemini-2.5-flash',
    history: [] // Array<{ role: 'user' | 'assistant', content: string }>
  };

  const el = {
    btnOpenTop: document.getElementById('btnOpenAiTop'),
    fabBtn: document.getElementById('aiFabBtn'),
    drawer: document.getElementById('aiDrawer'),
    backdrop: document.getElementById('aiDrawerBackdrop'),
    btnClose: document.getElementById('btnCloseAiDrawer'),
    btnClear: document.getElementById('btnClearAiChat'),
    modelStatus: document.getElementById('aiModelStatus'),
    configBanner: document.getElementById('aiConfigBanner'),
    messages: document.getElementById('aiMessages'),
    suggestions: document.getElementById('aiSuggestions'),
    form: document.getElementById('aiChatForm'),
    input: document.getElementById('aiChatInput'),
    sendBtn: document.getElementById('aiSendBtn')
  };

  if (!el.drawer || !el.form) return;

  function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  function formatMarkdown(raw) {
    // Escape HTML first to prevent XSS, then apply lightweight Markdown formatting
    let html = escapeHtml(raw || '');

    // Code blocks ```...```
    html = html.replace(/```[\w]*\n([\s\S]*?)```/g, function (_, code) {
      return '<pre class="ai-code-block"><code>' + code.trim() + '</code></pre>';
    });

    // Inline code `...`
    html = html.replace(/`([^`\n]+)`/g, '<code class="ai-inline-code">$1</code>');

    // Bold **...**
    html = html.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');

    // Italic *...*
    html = html.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, '$1<em>$2</em>');

    // Process lines for headings & lists
    const lines = html.split('\n');
    const out = [];
    let inUl = false;
    let inOl = false;

    function closeLists() {
      if (inUl) { out.push('</ul>'); inUl = false; }
      if (inOl) { out.push('</ol>'); inOl = false; }
    }

    for (const line of lines) {
      const trimmed = line.trim();
      const ulMatch = trimmed.match(/^[-*]\s+(.+)$/);
      const olMatch = trimmed.match(/^\d+\.\s+(.+)$/);
      const hMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);

      if (hMatch) {
        closeLists();
        out.push('<p class="ai-md-heading">' + hMatch[2] + '</p>');
      } else if (ulMatch) {
        if (inOl) { out.push('</ol>'); inOl = false; }
        if (!inUl) { out.push('<ul class="ai-md-list">'); inUl = true; }
        out.push('<li>' + ulMatch[1] + '</li>');
      } else if (olMatch) {
        if (inUl) { out.push('</ul>'); inUl = false; }
        if (!inOl) { out.push('<ol class="ai-md-list">'); inOl = true; }
        out.push('<li>' + olMatch[1] + '</li>');
      } else if (trimmed === '') {
        closeLists();
      } else {
        closeLists();
        out.push('<p>' + line + '</p>');
      }
    }
    closeLists();

    return out.join('');
  }

  function scrollToBottom() {
    el.messages.scrollTop = el.messages.scrollHeight;
  }

  function openDrawer() {
    state.isOpen = true;
    el.drawer.classList.add('open');
    el.drawer.setAttribute('aria-hidden', 'false');
    el.backdrop.classList.remove('hidden');
    setTimeout(function () {
      el.input.focus();
    }, 180);
  }

  function closeDrawer() {
    state.isOpen = false;
    el.drawer.classList.remove('open');
    el.drawer.setAttribute('aria-hidden', 'true');
    el.backdrop.classList.add('hidden');
  }

  async function checkStatus() {
    try {
      const res = await fetch('/api/assistant/status');
      if (!res.ok) return;
      const data = await res.json();
      state.configured = Boolean(data.configured);
      state.model = data.model || state.model;
      el.modelStatus.textContent = state.configured
        ? 'Gemini (' + state.model + ')'
        : 'API Key Required';
      el.configBanner.classList.toggle('hidden', state.configured);
    } catch (_) {
      // Keep default UI state if status check fails silently
    }
  }

  function removeWelcomeIfPresent() {
    const welcome = el.messages.querySelector('.ai-welcome');
    if (welcome) welcome.remove();
  }

  function appendMessage(role, content, toolsUsed) {
    removeWelcomeIfPresent();

    const wrapper = document.createElement('div');
    wrapper.className = 'ai-msg ai-msg-' + role;

    const bubble = document.createElement('div');
    bubble.className = 'ai-msg-bubble';

    if (role === 'assistant') {
      bubble.innerHTML = formatMarkdown(content);
      if (Array.isArray(toolsUsed) && toolsUsed.length > 0) {
        const toolsRow = document.createElement('div');
        toolsRow.className = 'ai-tools-row';
        toolsUsed.forEach(function (toolName) {
          const pill = document.createElement('span');
          pill.className = 'ai-tool-pill';
          pill.textContent = TOOL_LABELS[toolName] || toolName;
          toolsRow.appendChild(pill);
        });
        bubble.appendChild(toolsRow);
      }
    } else {
      bubble.textContent = content;
    }

    wrapper.appendChild(bubble);
    el.messages.appendChild(wrapper);
    scrollToBottom();
    return wrapper;
  }

  function appendTypingIndicator() {
    removeWelcomeIfPresent();
    const wrapper = document.createElement('div');
    wrapper.className = 'ai-msg ai-msg-assistant ai-typing-msg';
    wrapper.innerHTML =
      '<div class="ai-msg-bubble ai-typing-bubble">' +
      '<span class="ai-dot"></span><span class="ai-dot"></span><span class="ai-dot"></span>' +
      '</div>';
    el.messages.appendChild(wrapper);
    scrollToBottom();
    return wrapper;
  }

  function appendError(message) {
    removeWelcomeIfPresent();
    const wrapper = document.createElement('div');
    wrapper.className = 'ai-msg ai-msg-error';
    const bubble = document.createElement('div');
    bubble.className = 'ai-msg-bubble';
    bubble.textContent = message;
    wrapper.appendChild(bubble);
    el.messages.appendChild(wrapper);
    scrollToBottom();
  }

  async function sendMessage(text) {
    const prompt = (text || '').trim();
    if (!prompt || state.isSending) return;

    state.isSending = true;
    el.sendBtn.disabled = true;
    el.input.value = '';
    el.input.style.height = 'auto';

    appendMessage('user', prompt);
    const typingEl = appendTypingIndicator();

    try {
      const res = await fetch('/api/assistant/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: prompt,
          history: state.history
        })
      });

      const data = await res.json().catch(function () { return {}; });
      typingEl.remove();

      if (!res.ok) {
        const detail = data.detail || 'Failed to get a response from Gemini.';
        appendError(detail);
        if (res.status === 400) {
          el.configBanner.classList.remove('hidden');
        }
        return;
      }

      const reply = data.reply || 'No response generated.';
      state.history.push({ role: 'user', content: prompt });
      state.history.push({ role: 'assistant', content: reply });
      appendMessage('assistant', reply, data.tools_used);
    } catch (err) {
      typingEl.remove();
      appendError('Network error while contacting the AI Assistant: ' + err.message);
    } finally {
      state.isSending = false;
      el.sendBtn.disabled = false;
      el.input.focus();
    }
  }

  function clearChat() {
    state.history = [];
    el.messages.innerHTML =
      '<div class="ai-welcome">' +
      '  <p class="ai-welcome-title">Ask anything about your Letterboxd data</p>' +
      '  <p class="ai-welcome-sub">I can query your films, ratings, directors, genres, diary history, and IMDb comparisons.</p>' +
      '  <div class="ai-suggestions" id="aiSuggestions">' +
      '    <button class="ai-suggestion-chip" data-prompt="Summarize my movie taste based on my top genres, directors, and rating habits.">Summarize my movie taste</button>' +
      '    <button class="ai-suggestion-chip" data-prompt="Which films did I rate significantly higher than IMDb?">Films I loved more than IMDb</button>' +
      '    <button class="ai-suggestion-chip" data-prompt="Recommend 5 movies I would love based on my 5-star ratings and favorite directors.">Recommend 5 movies for me</button>' +
      '    <button class="ai-suggestion-chip" data-prompt="Compare my watch count and average rating across different years in my diary.">Compare my diary years</button>' +
      '  </div>' +
      '</div>';
  }

  // Event listeners
  if (el.btnOpenTop) el.btnOpenTop.addEventListener('click', openDrawer);
  if (el.fabBtn) el.fabBtn.addEventListener('click', openDrawer);
  if (el.btnClose) el.btnClose.addEventListener('click', closeDrawer);
  if (el.backdrop) el.backdrop.addEventListener('click', closeDrawer);
  if (el.btnClear) el.btnClear.addEventListener('click', clearChat);

  el.messages.addEventListener('click', function (e) {
    const chip = e.target.closest('.ai-suggestion-chip');
    if (chip && chip.dataset.prompt) {
      sendMessage(chip.dataset.prompt);
    }
  });

  el.form.addEventListener('submit', function (e) {
    e.preventDefault();
    sendMessage(el.input.value);
  });

  el.input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage(el.input.value);
    }
  });

  el.input.addEventListener('input', function () {
    el.input.style.height = 'auto';
    el.input.style.height = Math.min(el.input.scrollHeight, 120) + 'px';
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && state.isOpen) {
      closeDrawer();
    }
  });

  checkStatus();
})();

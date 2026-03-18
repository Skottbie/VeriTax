// Test TG API connectivity through proxy
const url = 'https://api.telegram.org/bot__TELEGRAM_BOT_TOKEN__/getMe';

fetch(url)
  .then(r => r.json())
  .then(d => console.log('SUCCESS:', JSON.stringify(d)))
  .catch(e => console.error('FAIL:', e.message));

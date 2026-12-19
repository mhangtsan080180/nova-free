// One private random salt per Chrome profile. No browser/account identifier.
let loading;
async function profile() {
  const {salt} = await chrome.storage.local.get('salt');
  if (salt) return salt;
  const value = crypto.randomUUID();
  await chrome.storage.local.set({salt:value});
  return value;
}
chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (message !== 'profile' || sender.id !== chrome.runtime.id || sender.tab?.incognito) return;
  loading ??= profile();
  loading.then(respond, () => { loading = null; respond(null); });
  return true;
});

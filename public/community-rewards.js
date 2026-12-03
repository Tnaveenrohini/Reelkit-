/* Rewards are shown in both community feeds. The server owns eligibility and balances. */
window.wrRewards = (() => {
  let summary = {};
  const format = value => Number(value).toLocaleString('en-IN');
  const eventDate = timestamp => new Intl.DateTimeFormat('en-IN', {
    day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Asia/Kolkata'
  }).format(timestamp * 1000);

  async function refresh() {
    try { summary = await capi('/api/c/rewards?summary=true'); }
    catch { summary = {}; }
  }

  function navigation() {
    if (!summary.available || location.hash === '#rewards') return null;
    return h('a', {class:'btn sm mp3b', href:'#rewards'}, 'Rewards');
  }

  function saveFile(href, filename) {
    const download = h('a', {href, download:filename, rel:'noopener'});
    document.body.append(download);
    download.click();
    download.remove();
  }

  function handleDownload(event, link, item, normalDownload) {
    if (!summary.active || !summary.eligible || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return false;
    event.preventDefault();
    if (link.dataset.downloading) return true;
    link.dataset.downloading = 'true';
    link.setAttribute('aria-busy', 'true');
    (async () => {
      try {
        const response = await fetch(`${API}/api/c/rewards/items/${item.id}/download`, {
          method:'POST', credentials:'same-origin'
        });
        if (response.status === 409) {
          normalDownload();
          saveFile(link.href, link.download);
          return;
        }
        if (!response.ok) {
          const error = await response.json().catch(() => ({}));
          throw new Error(error.detail || 'The download could not be saved.');
        }
        const url = URL.createObjectURL(await response.blob());
        saveFile(url, link.download);
        setTimeout(() => URL.revokeObjectURL(url), 30000);
        item.downloads_count++;
        const points = Number(response.headers.get('X-WaveRise-Points'));
        if (points > 0) toast(`+${points} event points`);
      } catch (error) {
        toast(nice(error));
      } finally {
        delete link.dataset.downloading;
        link.removeAttribute('aria-busy');
      }
    })();
    return true;
  }

  function redeemPanel(event, reload) {
    const member = event.member;
    const panel = h('section', {class:'reward-panel'}, h('h2', {}, 'Your reward'));
    if (!member?.eligible) {
      if (event.claims_open) panel.append(h('p', {}, 'Continue with Google to see your points and claim a gift card.'),
        h('a', {class:'btn',href:'/api/auth/google/start?next='+encodeURIComponent(location.pathname+'#rewards')}, 'Continue with Google'));
      else panel.append(h('p', {}, 'The event has ended.'));
      return panel;
    }
    panel.append(h('p', {class:'reward-balance'}, `${format(member.balance)} available points`));
    const claim = member.claim;
    if (claim?.status === 'fulfilled') {
      panel.append(h('p', {}, 'Your gift card is ready. Redeem this private code on Amazon.in.'), h('code', {class:'reward-code'}, claim.code));
    } else if (claim?.status === 'pending') {
      panel.append(h('p', {}, 'Your claim is under review. Check back here for your gift code.'));
    } else if (!event.claims_open) {
      panel.append(h('p', {}, 'Claims are closed.'));
    } else if (!event.remaining) {
      panel.append(h('p', {}, 'All gift cards in this batch are currently reserved.'));
    } else if (member.balance < event.points_required) {
      panel.append(h('p', {}, `Earn ${format(event.points_required - member.balance)} more points to claim.`));
    } else {
      const status = h('p', {role:'status'});
      const button = h('button', {type:'button', class:'btn'}, `Claim ₹${event.gift_value} gift card`);
      button.onclick = async () => {
        button.disabled = true;
        try { await capi('/api/c/rewards/claim', {method:'POST'}); await reload(); }
        catch (error) { status.textContent = nice(error); button.disabled = false; }
      };
      panel.append(button, status);
    }
    if (claim?.status === 'declined') panel.append(h('p', {}, 'Your previous claim was declined. Its points were returned.'));
    return panel;
  }

  async function show(container) {
    container.replaceChildren(chead('Community Rewards'), cnote('Loading rewards…'));
    try {
      const event = await capi('/api/c/rewards');
      if (!container.isConnected) return;
      if (!event.available) {
        container.replaceChildren(chead('Community Rewards'), cnote('The rewards event has not opened yet.'));
        return;
      }
      const ranking = h('ol', {class:'reward-ranking'}, event.leaderboard.map(person =>
        h('li', {}, h('a', {href:'#u/'+encodeURIComponent(person.username)}, '@'+person.username), h('b', {}, format(person.points)))));
      const rules = h('section', {class:'reward-panel'}, h('h2', {}, 'How to earn points'),
        h('ul', {}, h('li', {}, `${event.publish_points} points per original ringtone or wallpaper approved for the event.`),
          h('li', {}, `${event.download_points} points per unique approved download from another creator, up to ${event.download_cap} a day.`)),
        h('p', {}, 'Each Google-verified account can claim one gift card. Claims are reviewed and depend on stock.'),
        h('p', {}, 'Claim deadline: '+eventDate(event.claim_deadline)+' (India time).'));
      if (event.active) rules.append(h('div', {class:'row'}, h('a', {class:'btn sm',href:'#upload'}, 'Upload'),
        h('a', {class:'btn sm mp3b',href:location.pathname}, 'Browse downloads')));
      container.replaceChildren(chead('Community Rewards'),
        h('div', {class:'reward-banner'}, h('strong', {}, `${format(event.points_required)} points = ₹${event.gift_value} Amazon.in gift card`),
          h('p', {}, `${event.remaining} of ${event.capacity} available · ${event.active ? 'Ends' : 'Ended'} ${eventDate(event.ends)} (India time)`)),
        h('div', {class:'reward-grid'}, redeemPanel(event, () => show(container)), rules),
        h('section', {class:'reward-panel'}, h('h2', {}, 'Points leaderboard'), event.leaderboard.length ? ranking : h('p', {}, 'Earn the first points to appear here.')),
        h('section', {class:'reward-panel reward-charity'}, h('h2', {}, 'Meals for children'),
          h('p', {}, `WaveRise pledges ${event.charity_percent}% of the ad revenue it receives for the event period toward meals for children in orphanages.`)));
    } catch (error) {
      if (container.isConnected) container.replaceChildren(chead('Community Rewards'), cnote(nice(error), true));
    }
  }

  return {refresh, navigation, handleDownload, show};
})();

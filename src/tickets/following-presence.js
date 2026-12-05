// Mirror the live native viewer list onto matching ticket cards and rows.
// The retained Zendesk workspace owns presence. The workspace-wide announcement can stay stale.
(() => {
  'use strict';

  const homeRoute = /^\/agent\/home(?:\/|$)/;
  const titleSelector = '[data-test-id="nah-tasks-item-title"]';
  const homeTitles = '[data-test-id="nah-tasks-list"] ' + titleSelector;
  const tableSubjects =
    '[data-test-id="generic-table-body"] td[data-test-id="ticket-table-cells-subject"]';
  const ticketLink = /^\/(?:agent\/)?tickets\/(\d+)\/?$/;
  const avatarSelector = '#agentCollisionViewerList [data-test-id="collision-avatar"]';
  const tooltipSelector = '[data-test-id="collision-tooltip"]';
  const markers = '[elementtiming^="ticket_workspace/"]';
  const visibilityAttributes = ['hidden', 'aria-hidden', 'style'];
  const mounted = new Map();
  const visibilityAncestors = new Set();
  const tooltip = document.createElement('span');
  tooltip.className = 'zdh-following-tooltip';
  tooltip.setAttribute('aria-hidden', 'true');
  let active;
  let frame = 0;

  function hide() {
    active = undefined;
    tooltip.remove();
  }

  function positionTooltip() {
    if (!active) return;
    const rect = active.getBoundingClientRect();
    if (rect.bottom <= 0 || rect.top >= innerHeight) {
      hide();
      return;
    }
    const width = tooltip.offsetWidth;
    const height = tooltip.offsetHeight;
    const left = rect.left + (rect.width - width) / 2;
    tooltip.style.left = Math.max(8, Math.min(left, innerWidth - width - 8)) + 'px';
    tooltip.style.top =
      (rect.bottom + height <= innerHeight - 8 ? rect.bottom : rect.top - height) + 'px';
  }

  function show(button) {
    active = button;
    tooltip.textContent = button.getAttribute('aria-label');
    if (!tooltip.isConnected) document.body.append(tooltip);
    positionTooltip();
  }

  function dismissIfOutside(event) {
    if (active?.contains(event.relatedTarget) || tooltip.contains(event.relatedTarget)) return;
    hide();
  }

  tooltip.addEventListener('pointerleave', dismissIfOutside);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && active) hide();
  });
  addEventListener('scroll', positionTooltip, { capture: true, passive: true });
  addEventListener('resize', positionTooltip);

  function viewerData(avatar) {
    const id = avatar.getAttribute('aria-labelledby');
    const label = id && document.getElementById(id);
    const text = label?.matches(tooltipSelector) && label.textContent.trim();
    if (!text) return undefined;

    const split = text.lastIndexOf(' - ');
    const name = split === -1 ? text : text.slice(0, split);
    const status = split === -1 ? '' : text.slice(split + 3).toLowerCase();
    const image = avatar.querySelector('img');
    const url = image?.src;
    const initials = name
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => Array.from(part)[0])
      .join('')
      .toLocaleUpperCase();
    return { text, status, initials, photo: url?.startsWith('https://') ? url : '' };
  }

  function newAvatar() {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'zdh-following-avatar';
    button.addEventListener('pointerenter', () => show(button));
    button.addEventListener('pointerleave', (event) => {
      if (document.activeElement !== button) dismissIfOutside(event);
    });
    button.addEventListener('focus', () => show(button));
    button.addEventListener('blur', dismissIfOutside);
    button.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') event.stopPropagation();
    });
    button.addEventListener('click', (event) => {
      event.stopPropagation();
      show(button);
    });

    const initials = document.createElement('span');
    initials.setAttribute('aria-hidden', 'true');
    const photo = document.createElement('img');
    photo.alt = '';
    photo.hidden = true;
    photo.addEventListener('error', () => {
      photo.hidden = true;
    });
    button.append(initials, photo);
    return { button, initials, photo };
  }

  function render(title, viewers) {
    let group = mounted.get(title);
    if (!group) {
      const element = document.createElement('div');
      element.dataset.zdhFollowingViewers = '';
      element.setAttribute('role', 'group');
      element.setAttribute('aria-label', 'Ticket viewers');
      group = { element, avatars: new Map() };
      mounted.set(title, group);
    }
    if (title.matches(titleSelector)) {
      if (title.nextElementSibling !== group.element) title.after(group.element);
    } else if (group.element.parentElement !== title) {
      title.append(group.element);
    }

    for (const [source, avatar] of group.avatars) {
      if (viewers.has(source)) continue;
      if (active === avatar.button) hide();
      avatar.button.remove();
      group.avatars.delete(source);
    }
    for (const [source, data] of viewers) {
      let avatar = group.avatars.get(source);
      if (!avatar) {
        avatar = newAvatar();
        group.avatars.set(source, avatar);
        group.element.append(avatar.button);
      }
      if (avatar.button.getAttribute('aria-label') !== data.text) {
        avatar.button.setAttribute('aria-label', data.text);
        avatar.button.dataset.status = data.status;
        avatar.initials.textContent = data.initials;
        if (active === avatar.button) show(avatar.button);
      }
      if ((avatar.photo.getAttribute('src') || '') !== data.photo) {
        avatar.photo.hidden = !data.photo;
        if (data.photo) avatar.photo.src = data.photo;
        else avatar.photo.removeAttribute('src');
      }
    }
  }

  function remove(title, group) {
    if (group.element.contains(active)) hide();
    group.element.remove();
    mounted.delete(title);
  }

  const observer = new MutationObserver((records) => {
    if (
      frame ||
      !records.some(({ target, attributeName }) => {
        const element = target.nodeType === Node.ELEMENT_NODE ? target : target.parentElement;
        const affectsVisibility = visibilityAncestors.has(element);
        if (visibilityAttributes.includes(attributeName)) return affectsVisibility;
        return (
          (attributeName === 'class' && affectsVisibility) ||
          element?.closest(
            `${avatarSelector}, ${tooltipSelector}, ${titleSelector}, ${tableSubjects}`
          ) ||
          element?.matches('.workspace, ' + markers)
        );
      })
    )
      return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      sync();
    });
  });

  function clear() {
    observer.disconnect();
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    visibilityAncestors.clear();
    for (const [title, group] of mounted) remove(title, group);
  }

  function sync() {
    const selector = homeRoute.test(location.pathname)
      ? `${homeTitles}, ${tableSubjects}`
      : tableSubjects;
    const titles = document.querySelectorAll(selector);
    if (!titles.length) {
      clear();
      return;
    }

    // The main coordinator tracks child insertion and removal. Watch in-place updates here.
    observer.observe(document.body, {
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: [
        'aria-labelledby',
        'id',
        'src',
        'href',
        'elementtiming',
        'class',
        ...visibilityAttributes
      ]
    });

    const byTicket = new Map();
    for (const marker of document.querySelectorAll(markers)) {
      const id = marker.getAttribute('elementtiming').match(/^ticket_workspace\/(\d+)$/)?.[1];
      const workspace = marker.closest('.workspace');
      if (!id || !workspace || workspace.classList.contains('is-cached')) continue;
      const viewers = new Map();
      for (const avatar of workspace.querySelectorAll(avatarSelector)) {
        const data = viewerData(avatar);
        if (data) viewers.set(avatar, data);
      }
      if (viewers.size) byTicket.set(id, viewers);
    }

    const visibleTitles = new Set();
    visibilityAncestors.clear();
    for (const title of titles) {
      const link = title.querySelector('a[href]');
      const id = link?.pathname.match(ticketLink)?.[1];
      const viewers = link?.origin === location.origin && byTicket.get(id);
      if (!viewers) continue;
      // Retained cards and rows can reappear when an ancestor changes in place.
      for (let node = title; node && !visibilityAncestors.has(node); node = node.parentElement) {
        visibilityAncestors.add(node);
      }
      if (!title.getClientRects().length || title.closest('[hidden], [aria-hidden="true"]'))
        continue;
      visibleTitles.add(title);
      render(title, viewers);
    }
    for (const [title, group] of mounted) if (!visibleTitles.has(title)) remove(title, group);
  }

  globalThis.zdhFollowingPresence = { sync, clear };
})();

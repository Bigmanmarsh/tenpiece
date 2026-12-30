// Finds a free picture of whatever someone is saving for, or uses their own photo. Own photos never leave the browser.
const ask = async (host, q) => { const r = await fetch(`https://${host}/w/api.php?` + new URLSearchParams({ ...q, action: 'query', format: 'json', formatversion: 2, origin: '*' })); if (!r.ok) throw Error('busy'); return (await r.json()).query?.pages || []; };
const seen = new Map();
// Broad words bring back odd results, so these goals point at articles chosen by hand.
const COMMON = [[/^(cars?|motor|vehicle)$/, 'Toyota Corolla|Honda Civic|Toyota RAV4|Mercedes-Benz C-Class|Tesla Model 3|Kia Picanto'], [/^(house|home|apartment|flat|land)$/, 'Bungalow|House|Duplex (building)|Apartment|Terraced house|Cottage'],
  [/^(motor ?bike|motor ?cycle|bike|scooter)$/, 'Motorcycle|Scooter (motorcycle)|Honda Super Cub|Bicycle|Electric bicycle|Yamaha YZF-R1'], [/^(laptop|computer|pc|macbook)$/, 'Laptop|MacBook Air|ThinkPad|Microsoft Surface|Gaming computer|Desktop computer'],
  [/^(phone|smart ?phone|iphone)$/, 'Smartphone|IPhone 16|Samsung Galaxy S24|Google Pixel 9|IPhone 15'], [/^(wedding|marriage)$/, 'Wedding|Wedding cake|Wedding ring|Wedding dress|Wedding reception'], [/^(holiday|vacation|trip|travel|flight)$/, 'Beach|Santorini|Zanzibar|Eiffel Tower|Dubai|Airplane'],
  [/^(school|school fees|tuition|university|degree|masters?|education)$/, 'Graduation|Square academic cap|University|Classroom|Library'], [/^(business|shop|store|restaurant)$/, 'Retail|Market stall|Bakery|Restaurant|Boutique'], [/^(baby|child|children)$/, 'Infant bed|Baby transport|Infant clothing|Toy'],
  [/^(generator|solar|solar panels?|power)$/, 'Solar panel|Engine-generator|Rooftop solar power|Power inverter'], [/^(camera)$/, 'Digital camera|Mirrorless camera|Digital single-lens reflex camera|Camera lens'], [/^(emergency fund|emergency|savings|rainy day)$/, 'Piggy bank|Umbrella|Safe']];
const plain = t => t.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
export const tidy = t => t.trim().replace(/^(a|an|my|the|some|new|used|our)\s+/i, '').replace(/^(brand new|new|used|second hand)\s+/i, '');
// 'a red car' is still a car: words like these would send the search to a film or a tram
const core = t => { const k = tidy(t).replace(/\b(red|blue|black|white|silver|grey|gray|green|yellow|gold|pink|nice|good|great|small|big|cheap|first|dream|beautiful|fine|clean|decent|better|own|family|reliable|fast|foreign used|tokunbo|used|new)\s+/gi, '').trim(); return k || tidy(t); };
export const isCar = t => /^(car|motor|vehicle)$/i.test(core(t));

export async function search(text) {
  const t = tidy(text); if (t.length < 2) return []; const key = plain(t), hand = COMMON.find(([w]) => w.test(plain(core(t))))?.[1].split('|'); if (seen.has(key)) return seen.get(key);
  const pages = await ask('en.wikipedia.org', { ...(hand ? { titles: hand.join('|'), redirects: 1 } : { generator: 'search', gsrsearch: t, gsrlimit: 12 }), pilimit: 12, prop: 'pageimages', piprop: 'thumbnail|name', pithumbsize: 960, pilicense: 'free' });
  if (hand) pages.sort((a, b) => hand.indexOf(a.title) - hand.indexOf(b.title)); else pages.sort((a, b) => a.index - b.index);
  const top = plain(pages[0]?.title || '').replace(/ (sedan|car|console)$/, ''), fits = p => hand || p === pages[0] || !/\((.*\b)?(film|tv|series|band|album|song|novel|book|game|musician|company|disambiguation)\b.*\)|^list of/i.test(p.title) && (` ${plain(p.title)} `.includes(` ${key} `) || ` ${plain(p.title)} `.includes(` ${top} `));
  const used = new Set(), found = pages.filter(fits).filter(p => p.thumbnail && !/logo|flag_of|coat_of_arms|\bmap\b|_map|icon|signature/i.test(p.pageimage) && !used.has(p.pageimage) && used.add(p.pageimage))
    .slice(0, 6).map(p => ({ src: p.thumbnail.source, ar: p.thumbnail.width / p.thumbnail.height, title: p.title, file: p.pageimage, whole: /\.(png|svg)$/i.test(p.pageimage) }));
  seen.set(key, found); return found;
}
export async function credit(pic) { // free pictures still deserve their maker's name
  const [p] = await ask('commons.wikimedia.org', { titles: 'File:' + pic.file, prop: 'imageinfo', iiprop: 'extmetadata', iiextmetadatafilter: 'Artist|LicenseShortName' });
  const m = p?.imageinfo?.[0]?.extmetadata, words = h => new DOMParser().parseFromString(h || '', 'text/html').body.textContent.replace(/\s+/g, ' ').trim().slice(0, 60);
  return m ? [words(m.Artist?.value), words(m.LicenseShortName?.value)].filter(Boolean).join(', ') : '';
}
export async function own(file) {
  const b = await createImageBitmap(file, { imageOrientation: 'from-image' }), k = Math.min(1, 1000 / Math.max(b.width, b.height)), c = document.createElement('canvas');
  c.width = Math.round(b.width * k); c.height = Math.round(b.height * k); const x = c.getContext('2d'); x.fillStyle = '#fbfcfa'; x.fillRect(0, 0, c.width, c.height); x.drawImage(b, 0, 0, c.width, c.height);
  let src = c.toDataURL('image/jpeg', .8); for (let q = .65; src.length > 350000 && q > .2; q -= .15) src = c.toDataURL('image/jpeg', q);   // five goals, five photos, and it still has to fit
  return { src, ar: c.width / c.height, title: 'Your photo', own: true };
}
export const loads = src => new Promise(ok => { const i = new Image(); i.onload = () => ok(true); i.onerror = () => ok(false); i.src = src; });

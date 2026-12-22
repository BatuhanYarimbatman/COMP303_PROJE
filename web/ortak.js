// butun sayfalarin kullandigi kucuk fonksiyonlar
const bul = id => document.getElementById(id);
const sayi = n => n.toLocaleString("tr-TR");

// yazilari hep textContent ile koyuyoruz, mesajin icinde html varsa calismasin
function eleman(tur, yazi, sinif) {
  const e = document.createElement(tur);
  if (yazi !== undefined) e.textContent = yazi;
  if (sinif) e.className = sinif;
  return e;
}

const SAYFALAR = [["/", "Tara"], ["/toplu", "Toplu"], ["/canli", "Canlı"], ["/oyun", "Oyun"], ["/istatistik", "İstatistik"], ["/nasil", "Nasıl?"]];

function menuKur() {
  const ust = eleman("header", undefined, "ust");
  const marka = eleman("a", undefined, "marka");
  marka.href = "/";
  const logo = eleman("img");
  logo.src = "/logo.svg";
  logo.alt = "";
  marka.append(logo, "Red Foxes");
  const nav = eleman("nav");
  nav.setAttribute("aria-label", "Sayfalar");
  for (const [adres, ad] of SAYFALAR) {
    const a = eleman("a", ad);
    a.href = adres;
    if (location.pathname === adres) a.setAttribute("aria-current", "page");
    nav.append(a);
  }
  ust.append(marka, nav);
  document.body.prepend(ust);

  const alt = eleman("footer", undefined, "altlik");
  alt.append(eleman("p", "Red Foxes: Veysel Taşdemir, Batuhan Yarımbatman, Şule Hilal Özdemir"),
             eleman("p", "COMP 303, Yeditepe Üniversitesi. Sonuçlar tahmindir, yanılabilir."));
  document.body.append(alt);
}
menuKur();

async function yolla(adres, veri) {
  return (await fetch(adres, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(veri) })).json();
}

// [[ad, deger, ipucu], ...] -> yatay cubuklar
function cubuklar(kutu, veriler, renk, yaz = sayi) {
  const enBuyuk = Math.max(...veriler.map(v => v[1]), 1);
  kutu.replaceChildren(...veriler.map(([ad, deger, ipucu]) => {
    const satir = eleman("div", undefined, "cubuk");
    const yol = eleman("div", undefined, "yol");
    const dolu = eleman("i");
    dolu.style.width = deger / enBuyuk * 100 + "%";
    if (renk) dolu.style.setProperty("--renk", renk);
    yol.append(dolu);
    if (ipucu) yol.dataset.ipucu = ipucu;
    satir.append(eleman("span", ad), yol, eleman("b", yaz(deger)));
    return satir;
  }));
}

const seviyeBul = skor => skor >= 70 ? "YÜKSEK" : skor >= 40 ? "ORTA" : "DÜŞÜK";

// yarim daire gosterge. 40 ve 70 seviye sinirlari
function kadranKur(kutu) {
  const yay = (a, b, renk) => {
    const n = d => [150 - 120 * Math.cos(d * Math.PI / 100), 150 - 120 * Math.sin(d * Math.PI / 100)].map(x => x.toFixed(1)).join(" ");
    return `<path d="M${n(a)}A120 120 0 0 1 ${n(b)}" fill="none" stroke="var(--${renk})" stroke-width="30"/>`;
  };
  kutu.innerHTML = `<svg class="kadran" viewBox="0 0 300 206" role="img">${yay(0, 39.4, "dusuk")}${yay(40.6, 69.4, "orta")}${yay(70.6, 100, "yuksek")}
    <g class="ibre" style="transform:rotate(-90deg)"><path d="M143 150L150 46L157 150z" fill="var(--koyu)"/></g><circle cx="150" cy="150" r="13" fill="var(--koyu)"/>
    <text x="150" y="202" text-anchor="middle" font-size="36"></text></svg>`;
  return function (skor) {
    kutu.querySelector(".ibre").style.transform = `rotate(${skor * 1.8 - 90}deg)`;
    kutu.querySelector("text").textContent = skor;
    kutu.firstElementChild.setAttribute("aria-label", "Risk skoru " + skor + " / 100");
  };
}

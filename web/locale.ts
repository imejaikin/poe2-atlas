import { createContext, useContext } from 'react'

export type Language = 'en' | 'ru'
export const Locale = createContext<Language>('en')
export function useText() {
  const language = useContext(Locale)
  const t = (en: string, ru: string) => (language === 'ru' ? ru : en)
  const fmt = (n: number, decimals = 0) =>
    n.toLocaleString(language, {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    })
  return { language, t, fmt }
}

// Display translations only. The evaluator always receives the original input.
const translations = `Could the ring that converts all cold damage to lightning improve my build or break it?
Can I stack cold damage with Drenched and convert it all to lightning with the ring?
Does Branching Bolts work with Living Lightning II, and is it worth the points?
Do two Cinquedeas both extract extra impales?
With extra impale extraction on my daggers, should I still break armour?
Applying impales is harder than extracting them. What should I change?
How can I keep Eclipse active?
Why does Eclipse run out so quickly with just 30 maximum Darkness?
Can I build Glory for the next Eclipse while the current one is active?
Would Pervasive Profanity work in Eclipse?
I keep losing stealth and have to kill with Shadow Assault to reset Shroud. What can I change?
Why does Living Lightning break stealth?
Will Wind Dancer break stealth like Living Lightning?
Which supports should I use for Wind Dancer?
If mana is fine, would Wind Dancer be a better choice?
Does Living Lightning interfere with Blade of Night during Eclipse?
I have two copies of Herald of Thunder. What should I do?
Both weapon sets are off for Herald of Ice. Can you check my updated PoB?
What is The Coming Calamity? I couldn't find it in the passive tree.
I equipped the body armour and updated PoB. How much Spirit do I have, and which supports should I use for the Heralds?
How many points to Stormkeeper? Should I take it now?
I have no spare points. How far are Exposed to the Storm and Wild Storm?
Blade of Night clears faster on my first set. Would Wild Storm make the second stronger?
How do I apply these emotions to my amulet?
What should I do with Liquid Envy and Diluted Liquid Guilt?
Should I put Elemental Armament II in Blade of Night?
Was swapping Armour Demolisher for Living Lightning II in Blade of Night a good move?
Should I put Armour Explosion in Ethereal Knives?
Can you simulate stacking impales with Ethereal Knives on set two and finishing with Shadow Assault on set one?
Ethereal Knives uses set two and the daggers are shared. Could PoB have missed that?
Can I switch to Whirling Blades with this ring?
Can Blade of Night do something like Living Lightning?
Can Rage work with Darkness? I thought they were opposites.
Do we have a source of Rage on melee hit?
Can Winter's Bite be upgraded with Verisium yet? How?
My first Blade of Night from stealth freezes enemies. How does Winter's Bite work here?
Would Polcirkeln fit this build?
I have Grip of Winter and Polcirkeln. Which could we use?
When I get a level five support, should I take Heft or Pure Brutality?
Why is Bloodstalker unavailable after changing ascendancy?
What are Remnants of Kalguur and Runic Ward for?
Why does PoB show red text for Leylines?
The game shows 101 Spirit. Why is PoB different?
Which aura should I use with 40 Spirit?
How should I use a Delirium Tablet?
Can I use a Delirium Tablet on any map?
Which orb adds a fourth support socket?
I keep running out of mana. Should I go back to the old Mail Breaker for its physical damage and mana leech?
With just one Kraken dagger, which gems should I change for lightning?
Should I replace the Dexterity on Chimeric Sever? I think I have enough.
How much does a decent physical Cinquedea cost on trade?
How much is Winter's Bite now? Can we afford it?
What is the going rate for gloves with +2 melee and lightning damage?
How many Chaos Orbs is this worth after exchanging currency?
I updated PoB. Does it look right?
I updated PoB. Check the damage and setup on both sets.
Check my resistances. Which runes should go in the body armour?
Where should I spend two passive points?
Should we rebuild the tree after changing direction several times?
What about here?
Is this one better once I get a level five gem?
Find boots with 30% movement speed, life and chaos resistance on trade.
What do you think of these boots?
Servers are going down for a patch. What will change?
How much should I list this for?
Which mods would make two Exalted Orbs on this Jaw Trap worthwhile?
How should I craft Shocking Cinquedea of Infusion?
Perfect or Greater?
Is it worth crafting?
Which build guide were we following?
Where should I put one passive point?
Where are we headed?
Blade of Night stopped working when I disabled the first set. What went wrong?
Which passives can I drop?
Should I exchange my Vaal Orbs?
Find the best daggers for 15 Exalted Orbs on trade.
Which ring converts all cold damage to lightning?
A ring that shatters chilled enemies
Which passive gives lightning an extra chain?
Which dagger extracts an extra impale?`.split('\n')
export function questionText(id: string, original: string, language: Language, standard: boolean) {
  return language === 'en' && standard ? translations[Number(id) - 1] || original : original
}

const conditions: Record<string, string> = {
  'Opening blow with this weapon. Check per-target limits for the current patch.':
    'Нанеси первый удар этим оружием. Проверь ограничения на одну цель в текущем патче.',
  'Requires a hit with the referenced weapon against a frozen target.':
    'Ударь замороженную цель указанным оружием.',
  'Kill an enemy chilled by your hits. This does not apply Freeze.':
    'Убей врага, охлаждённого твоим ударом. Сама заморозка при этом не накладывается.',
  'The enemy must die while frozen.': 'Враг должен погибнуть, пока действует заморозка.',
  'Buff active and a non-Herald attack hit caused the shatter.':
    'Включи герольда. Расколоть врага должен удар атаки, которая сама не является герольдом.',
  'Only while the skill is active. This does not grant permanent stealth.':
    'Работает, пока умение активно. Постоянной скрытности не даёт.',
  'Requires gaining Darkness for the referenced skill. Check active skill restrictions.':
    'Набирай тьму для указанного умения. Проверь ограничения активного умения.',
  'Requires maximum Glory.': 'Нужен максимальный запас славы.',
  'Use the impaling part of the skill. Spectral behaviour can differ.':
    'Используй часть умения, которая накладывает прокол. У призрачной версии эффект может отличаться.',
  'Requires a supported attack hit and a remaining impale.':
    'Нужны удар усиленной атакой и хотя бы один оставшийся прокол.',
  'Only for the supported skill.': 'Ограничение действует только на усиленное умение.',
  'Full conversion can remove the damage input. Verify the final hit.': 'Полная конвертация может убрать исходный тип урона. Проверь итоговый удар.',
  'The explosion must trigger and have surrounding targets.': 'Взрыв должен сработать рядом с другими целями.',
  'While active, kill a shocked enemy with a non-Herald attack hit.': 'При активном эффекте убей врага под шоком ударом атаки, которая не является вестником.',
  'After the qualifying kill, land subsequent attack hits.': 'После нужного убийства наноси следующие удары атакой.',
  'Requires sufficient overkill from a non-Herald attack while active.': 'Нужен избыточный урон от атаки, которая не является вестником.',
  'Requires the explosion and nearby enemies.': 'Нужны взрыв и враги вблизи.',
  'Requires this buff and an enemy you ignite.': 'Нужны активный эффект и подожжённый тобой враг.',
  'During this ignite, additional ignites are prevented.': 'До окончания этого поджога новый поджог невозможен.',
  'Use the part of the skill that creates a shade.': 'Используй ту часть умения, которая создаёт тень.',
  'Requires the dagger hit.': 'Требуется попадание кинжалом.',
  'Requires allocating this passive. Check ascendancy and recovery restrictions.': 'Возьми пассивку. Проверь класс восхождения и ограничения восстановления.',
  'Requires this ascendancy passive and a target you electrocute.': 'Нужны эта пассивка восхождения и электризация цели.',
  'Apply the impale with this weapon.': 'Наложи прокол этим оружием.',
  'Hit with this base while the enemy has enough impales.':
    'Ударь этим оружием, пока на враге достаточно проколов.',
}
export const conditionRu = (s: string) =>
  conditions[s] || s.replace(/^Requires (.*) Damage as input\.$/, 'Исходный тип урона — $1.')
// Preserve questions as evaluated. Only substitute text for the published field dataset.
const fieldChat = `Is a second pair of daggers worth building for another weapon set?
What are four units of Crimson Iron useful for?
My Phantom Kris rolled seven maximum Darkness. Would it help this build?
Can I upgrade a magic amulet with two levels to melee skills?
My ring covers nearly half my fire resistance. What are my current PoB resistances?
When do ambush hits with a Mail Breaker break armour?
What do electrified impales from a Charged Dirk do?
Which is stronger for my build, Charged Dirk or Cinquedea?
Since switching to lightning I run out of mana. Check my recovery sources in PoB.
Can I switch from Assassin to Infiltrator without starting a new character?
What drawbacks do the guides mention and which build has been tested?
Are there any lightning dagger build guides?
How do points for weapon set one differ from regular passive points?
Where can I farm support gems after running out?
Where should I use my last level five support gem?
I need one more strength for The Coming Calamity. Check my attributes in PoB.
How can I re-enter stealth against a moving boss when I only have Shroud?
Which gems would help Blade of Night clear packs without Shadow Assault?
Is Stormkeeper worth taking on the tree temporarily instead of anointing it?
How much are the emotions for an amulet anoint on trade?
Why does my normal Distorted Amulet already have Bolstering Yell and Vengeful Fury?
How much should I ask for a Distorted Amulet with two allocated passives?
Is seven thousand gold enough for the trade fee on a dagger?
Should I sell Vaal Orbs or Exalted Orbs for chaos at current rates?
How much should I list a jewel with dagger damage and critical damage bonus for?
I bought a Dousing Charm. When does it consume charges?
Should I replace my Dousing Charm with a Thawing Charm?
Does ring position matter with Ingenuity?
What does Blackheart do for dagger attacks?
Soul Core of Tacati is expensive. What does it specifically grant in body armour?
Should I start crafting a chest for resale from a magic base with thorns?
Is a staff with mana and intelligence worth crafting for resale?
I have four normal Cinquedea bases. How should I start crafting them?
What should I replace with the one I bought?
Is Breaking Pin compatible with Ethereal Knives?
Why does PoB flag attribute requirements on Herald of Ice, Herald of Ash and Herald of Thunder?`.split('\n')

const bilingual: Record<string, string> = {
  P001: 'Why does armour mitigate so little damage from one large physical hit?',
  P002: 'Какая характеристика тотемов влияет на урон от Torchoak Step?',
  P003: 'Can I socket a support requiring combo in a skill that cannot build combo itself?',
  P004: 'Чем отличается действие уклонения и брони при входящей атаке?',
  P005: 'Можно держать Parry или нужно нажать перед самым ударом?',
  P006: 'What has to happen on a bow hit to trigger Herald of Ice?',
  P007: 'Сколько стихийных насыщений каждого типа можно накопить по умолчанию?',
  P008: 'With The Storm Lord, does lightning damage still give shock chance or build another effect?',
  P009: 'Как дополнительный снаряд Endless Munitions влияет на Rapid Shot?',
  P010: 'How does Spirit reservation work for a mix of persistent minions?',
  P011: 'Может ли союзник извлечь мои проколы своим ударом атаки?',
  P012: 'Which impale does a hit extract if the target has several?',
  P013: 'Почему после включения постоянного умения другим умениям доступно меньше духа?',
  P014: 'How does Frostflame from Blueflame Bracers help build freeze?',
  P015: 'Сколько проколов накладывает Winter’s Bite при ударе по замороженной цели?',
  P016: 'What determines poison damage and can a critical hit increase it through hit damage?',
  P017: 'Что запускает ответный удар при поддержании Duplicity рядом с монстром?',
  P018: 'How many seconds of stun immunity does Stone Charm give and when does it trigger?',
  P019: 'Почему в Blasphemy можно вставить проклятия, а Contagion нельзя?',
  P020: 'Why does the same hit leech less life against a different monster?',
  P021: 'What could I sell this for on the market?',
  P022: 'Это нормально?',
  P023: 'What do I do with this?',
  P024: 'Что изменилось в новом патче?',
}

export function fieldText(id: string, original: string, language: Language = 'en') {
  if (bilingual[id]) {
    const source = /[а-яё]/i.test(original) ? 'ru' : 'en'
    return language === source ? original : bilingual[id]
  }
  if (language === 'ru') return original
  return /^C\d{3}$/.test(id) ? fieldChat[Number(id.slice(1)) - 1] || original : original
}

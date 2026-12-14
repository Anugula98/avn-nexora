/**
 * State for a PIN code, from its first three digits. A suggestion the customer can change.
 * Prefixes shared by more than one state (such as 247, 396, 605 and 682) are left out, so the
 * customer chooses. Names match backend/tax/states.py.
 */
const RANGES: [from: number, to: number, state: string][] = [
  [110, 110, "Delhi"],
  [121, 136, "Haryana"],
  [141, 152, "Punjab"],
  [171, 177, "Himachal Pradesh"],
  [180, 193, "Jammu & Kashmir"],
  [194, 194, "Ladakh"],
  [201, 243, "Uttar Pradesh"],
  [248, 249, "Uttarakhand"],
  [250, 261, "Uttar Pradesh"],
  [263, 263, "Uttarakhand"],
  [271, 285, "Uttar Pradesh"],
  [301, 345, "Rajasthan"],
  [360, 361, "Gujarat"],
  [363, 395, "Gujarat"],
  [400, 402, "Maharashtra"],
  [403, 403, "Goa"],
  [404, 445, "Maharashtra"],
  [450, 488, "Madhya Pradesh"],
  [490, 497, "Chhattisgarh"],
  [500, 506, "Telangana"],
  [508, 509, "Telangana"],
  [515, 532, "Andhra Pradesh"],
  [534, 535, "Andhra Pradesh"],
  [560, 591, "Karnataka"],
  [600, 604, "Tamil Nadu"],
  [606, 606, "Tamil Nadu"],
  [608, 608, "Tamil Nadu"],
  [610, 643, "Tamil Nadu"],
  [670, 672, "Kerala"],
  [674, 681, "Kerala"],
  [683, 695, "Kerala"],
  [700, 736, "West Bengal"],
  [737, 737, "Sikkim"],
  [738, 743, "West Bengal"],
  [744, 744, "Andaman & Nicobar Islands"],
  [751, 770, "Odisha"],
  [781, 788, "Assam"],
  [793, 794, "Meghalaya"],
  [795, 795, "Manipur"],
  [796, 796, "Mizoram"],
  [797, 798, "Nagaland"],
  [799, 799, "Tripura"],
  [800, 812, "Bihar"],
  [821, 824, "Bihar"],
  [825, 835, "Jharkhand"],
  [841, 855, "Bihar"],
];

export function stateForPin(pin: string): string {
  if (!/^[1-9]\d{2}/.test(pin)) return "";
  const prefix = Number(pin.slice(0, 3));
  return RANGES.find(([from, to]) => prefix >= from && prefix <= to)?.[2] ?? "";
}

/** The state to show after the PIN changes. A state that did not come from the PIN is kept. */
export function stateAfterPinChange(oldPin: string, newPin: string, state: string): string {
  return !state || state === stateForPin(oldPin) ? stateForPin(newPin) : state;
}

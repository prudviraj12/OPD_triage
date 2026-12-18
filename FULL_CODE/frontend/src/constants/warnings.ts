// Only replace codes and their system-generated labels. Preserve additional clinical text.
const warnings: Record<string, string> = {
  RF_ACUTE_ABDOMEN: 'Acute abdomen',
  RF_ACUTE_PSYCHOSIS_AGITATION: 'Acute psychosis or agitation',
  RF_ALTERED_SENSORIUM: 'Altered consciousness',
  RF_ANAPHYLAXIS: 'Possible anaphylaxis',
  RF_BURNS_MAJOR: 'Major burns',
  RF_CHEST_PAIN_CARDIAC: 'Chest pain, possible cardiac cause',
  RF_CHILD_DANGER_SIGNS: 'Danger signs in a child',
  RF_DENGUE_WARNING: 'Dengue warning signs',
  RF_DKA_SIGNS: 'Signs of diabetic ketoacidosis (DKA)',
  RF_ECLAMPSIA_SIGNS: 'Signs of eclampsia',
  RF_EYE_EMERGENCY: 'Eye emergency',
  RF_HEAT_STROKE: 'Possible heat stroke',
  RF_HIGH_FEVER_INFANT: 'High fever in an infant',
  RF_HYPOGLYCAEMIA: 'Low blood sugar (hypoglycaemia)',
  RF_MENINGITIS_SIGNS: 'Signs of meningitis',
  RF_POISONING: 'Possible poisoning',
  RF_PREGNANCY_BLEEDING: 'Bleeding during pregnancy',
  RF_REDUCED_FETAL_MOVEMENT: 'Reduced fetal movement',
  RF_RESP_DISTRESS: 'Respiratory distress',
  RF_SCORPION_STING: 'Scorpion sting',
  RF_SEIZURE: 'Seizure',
  RF_SEPSIS_SIGNS: 'Signs of sepsis',
  RF_SEVERE_BLEEDING: 'Severe bleeding',
  RF_SEVERE_DEHYDRATION: 'Severe dehydration',
  RF_SNAKEBITE: 'Snakebite',
  RF_STROKE_SIGNS: 'Signs of stroke',
  RF_SUICIDAL: 'Risk of suicide',
  RF_TESTICULAR_TORSION: 'Possible testicular torsion',
  RF_THUNDERCLAP_HEADACHE: 'Sudden severe headache (thunderclap)',
  RF_TRAUMA_MAJOR: 'Major trauma',
}

export function warningLabel(id: string, message = id) {
  const generated = id.slice(3).replaceAll('_', ' ').toLowerCase()
  if (message !== id && message.toLowerCase() !== generated) return message
  return warnings[id] ?? message
}

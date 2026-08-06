export type SeedThesisPreset = {
  id: string;
  topic: string;
  label: string;
  thesis: string;
};

export const seedThesisPresets: readonly SeedThesisPreset[] = [
  {
    id: "education-judgment",
    topic: "Education",
    label: "Independent judgment",
    thesis: "Public education should cultivate independent judgment rather than obedience to authority.",
  },
  {
    id: "education-curriculum",
    topic: "Education",
    label: "Curriculum and values",
    thesis: "A society's curriculum reveals which classes, traditions, and national values it seeks to preserve.",
  },
  {
    id: "education-women",
    topic: "Education",
    label: "Education of women",
    thesis: "Educating women transforms not only households but the intellectual character of society.",
  },
  {
    id: "labor-moral-discipline",
    topic: "Labor",
    label: "Work as moral virtue",
    thesis: "A culture that treats constant work as a moral virtue turns ambition into social discipline.",
  },
  {
    id: "labor-industrial-efficiency",
    topic: "Labor",
    label: "Industrial efficiency",
    thesis: "Industrial efficiency increases wealth but risks reducing workers to interchangeable instruments.",
  },
  {
    id: "inequality-education",
    topic: "Inequality",
    label: "Unequal education",
    thesis: "Unequal access to education reproduces economic and political hierarchy across generations.",
  },
  {
    id: "inequality-inheritance",
    topic: "Inequality",
    label: "Merit and inheritance",
    thesis: "A society cannot claim that merit determines success while inherited wealth controls opportunity.",
  },
  {
    id: "public-opinion-popularity",
    topic: "Public life",
    label: "Popularity and truth",
    thesis: "Public judgment becomes less free when popularity is mistaken for truth.",
  },
  {
    id: "public-opinion-press",
    topic: "Public life",
    label: "Power of mass communication",
    thesis: "Mass communication can widen public debate while concentrating power in those who direct attention.",
  },
  {
    id: "science-moral-agency",
    topic: "Science and ideas",
    label: "Science and moral agency",
    thesis: "Scientific explanations of human behavior remain incomplete when they ignore moral agency.",
  },
  {
    id: "empire-civilization",
    topic: "History and politics",
    label: "Empire and civilization",
    thesis: "Imperial expansion often presents domination as a civilizing mission.",
  },
  {
    id: "reform-institutions",
    topic: "History and politics",
    label: "Durable political reform",
    thesis: "Political reform lasts only when institutions change alongside public ideals.",
  },
];

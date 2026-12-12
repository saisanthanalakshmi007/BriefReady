/**
 * Fictional sample project requests for quick one-click testing (matches Scenarios 1–6).
 */
export const SAMPLE_REQUESTS = [
  {
    id: "bakery-vague",
    label: "Vague Bakery Website",
    projectType: "website",
    requestText: "Build a modern website for my bakery as soon as possible.",
    sampleReply:
      "We need 4 pages: Home, Menu, About, and Contact. Launch by 15 February. We will send all photos.",
  },
  {
    id: "bakery-detailed",
    label: "Detailed 5-Page Bakery",
    projectType: "website",
    requestText:
      "We need a five-page bakery website with a home page, menu, about page, contact page and gallery. It should be ready by 30 January. Our budget is ₹25,000.",
    sampleReply:
      "We will provide the photos and menu text. Sign-off happens once all 5 pages work on mobile and desktop.",
  },
  {
    id: "bakery-contradiction",
    label: "Contradicting Page Count",
    projectType: "website",
    requestText:
      "Build a three-page website. We need five separate pages for home, menu, gallery, contact and about.",
    sampleReply: "Let's go with five separate pages: Home, Menu, Gallery, Contact, and About.",
  },
  {
    id: "bakery-negation",
    label: "Website With Exclusion",
    projectType: "website",
    requestText:
      "Build a bakery website with a menu page and contact form. No online payment is required.",
    sampleReply: "Our budget is ₹18,000 and we want it live by 20 March.",
  },
  {
    id: "mobile-app-minimal",
    label: "Minimal Mobile App",
    projectType: "mobile_app",
    requestText: "Create an app.",
    sampleReply: "It should run on Android and iOS with Login, Home, and Profile screens.",
  },
  {
    id: "design-project",
    label: "Design Project",
    projectType: "design_project",
    requestText:
      "Design a clean logo and Figma wireframes for our neighborhood coffee shop quickly.",
    sampleReply: "We need 5 screens in Figma plus SVG logo exports by 10 February.",
  },
];

export const PROJECT_TYPE_OPTIONS = [
  {
    value: "website",
    label: "Website",
    description: "Checks pages, features, constraints, content, deadline, budget, roles & done criteria",
  },
  {
    value: "mobile_app",
    label: "Mobile App",
    description: "Checks iOS/Android platforms, screens, user flows, features, constraints & timeline",
  },
  {
    value: "design_project",
    label: "Design Project",
    description: "Checks design deliverables, file formats, screen/asset counts, brand copy & sign-off",
  },
];

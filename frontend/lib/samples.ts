import type { CandidateProfile } from "./types";

export const EMPTY_PROFILE: CandidateProfile = {
  personal: {
    name: "",
    headline: "",
    email: "",
    phone: "",
    location: "",
    linkedin: "",
    github: "",
    website: "",
  },
  summary: "",
  experience: [],
  education: [],
  projects: [],
  skills: [],
  certifications: [],
  languages: [],
  custom_sections: [],
};

export const SAMPLE_PROFILE: CandidateProfile = {
  personal: {
    name: "Maya Lin",
    headline: "Backend Software Engineer",
    email: "maya.lin@example.com",
    phone: "(555) 123-4567",
    location: "Austin, TX",
    linkedin: "linkedin.com/in/mayalin",
    github: "github.com/mayalin",
    website: "",
  },
  summary:
    "Backend engineer with 4+ years building reliable Python APIs, relational data pipelines, and containerized services.",
  experience: [
    {
      id: "exp-1",
      position: "Backend Engineer",
      company: "CloudScale LLC",
      location: "Austin, TX",
      duration: "Jan 2022 - Present",
      bullets: [
        "Built FastAPI microservices serving 1.2M daily requests backed by PostgreSQL",
        "Containerized background workers with Docker, reducing release cycle time by 40%",
        "Designed automated pytest integration suites covering core billing endpoints",
      ],
    },
    {
      id: "exp-2",
      position: "Software Engineer",
      company: "Northstar Data",
      location: "Remote",
      duration: "Jun 2020 - Dec 2021",
      bullets: [
        "Implemented REST APIs and SQL ETL jobs processing 500GB of weekly telemetry",
        "Collaborated with frontend engineers on TypeScript schema contracts",
      ],
    },
  ],
  education: [
    {
      id: "edu-1",
      institution: "University of Texas at Austin",
      degree: "B.S.",
      field: "Computer Science",
      duration: "2016 - 2020",
      gpa: "3.85/4.0",
      highlights: ["Relevant Coursework: Distributed Systems, Databases"],
    },
  ],
  projects: [
    {
      id: "proj-1",
      name: "QueuePulse",
      role: "Creator",
      duration: "2024",
      url: "https://github.com/mayalin/queuepulse",
      technologies: ["Python", "FastAPI", "Redis", "Docker"],
      bullets: [
        "Built a lightweight worker health monitor exporting Prometheus metrics",
      ],
    },
  ],
  skills: ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis", "TypeScript", "Git", "REST APIs"],
  certifications: [
    {
      name: "AWS Certified Developer - Associate",
      issuer: "Amazon Web Services",
      date: "2023",
      url: "",
    },
  ],
  languages: ["English (Native)"],
  custom_sections: [],
};

export const SAMPLE_JD = `Senior Python Backend Engineer

Responsibilities:
- Architect and scale low-latency REST APIs and asynchronous job workers
- Partner with platform teams to improve observability and deployment reliability

Requirements:
- 4+ years of backend engineering experience with Python and FastAPI
- Strong relational database design with PostgreSQL and caching with Redis
- Experience containerizing services with Docker
- Production experience with Kubernetes and Go
- Bachelor's degree in Computer Science or related field

Nice to have:
- Experience with AWS and CI/CD pipelines
`;

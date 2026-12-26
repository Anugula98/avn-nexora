import type { Metadata } from "next";
import { PrintConfigurator } from "@/components/printing/PrintConfigurator";
import { Questions } from "@/components/ui/questions";

export const metadata: Metadata = {
  title: "Custom 3D Printing | AVN Nexora",
  description:
    "Upload your STL, 3MF, OBJ, or STEP 3D model, preview dimensions in 3D, and configure material, colour, layer height, infill, and finishing.",
};

const questions = [
  { id: "material", title: "Which material should I choose?", answer: "PLA+ suits models, prototypes and gifts. PETG suits tough working parts, and ABS suits parts that must handle heat. TPU 95A bends, so it suits cases, seals and grips. Carbon-fibre PLA is the stiffest." },
  { id: "infill", title: "What does infill change?", answer: "Infill is how solid the inside is. 20% is enough for display parts. Choose 40% or more when the part carries a load. Open our sample part above and press “Cut open” to see the difference." },
  { id: "layers", title: "Which layer height is best?", answer: "Thin layers look smoother and take longer to print. Thick layers print faster and show more lines." },
  { id: "file", title: "Who can see my file?", answer: "Your file is uploaded when you choose it, so that we can measure it. Only you and our team can open it." },
];

export default function CustomPrintPage() {
  return (
    <div className="pg pg-plain">
      <PrintConfigurator />
      <section className="pg-section pg-made" aria-labelledby="print-questions">
        {/* eslint-disable-next-line @next/next/no-img-element -- a small picture of our own, already in WebP */}
        <img
          src="/storefront/pages/phone-case.webp" alt="Red flexible phone case with a honeycomb pattern" loading="lazy"
          className="pg-picture" style={{ aspectRatio: "7 / 5", objectPosition: "75% 50%" }}
        />
        <div>
          <h2 id="print-questions" className="mb-4">Not sure what to pick?</h2>
          <Questions items={questions} />
        </div>
      </section>
    </div>
  );
}

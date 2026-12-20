"use client";

import { useParams } from "next/navigation";
import LabelStudio from "@/components/labels/LabelStudio";

export default function AdminLabelStudioPage() {
  const params = useParams<{ id: string }>();
  const id = Number(params.id);
  if (!Number.isInteger(id) || id < 1) return <p className="py-4">That template does not exist.</p>;
  return <LabelStudio templateId={id} />;
}

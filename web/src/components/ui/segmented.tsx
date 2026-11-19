import { useId } from "react";

interface SegmentedProps<T extends string> {
  label: string;
  value: T;
  options: readonly { value: T; label: string }[];
  onChange: (value: T) => void;
}

/** A radio group drawn as joined buttons; native radios keep arrow-key navigation. */
export function Segmented<T extends string>({ label, value, options, onChange }: SegmentedProps<T>) {
  const name = useId();
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex overflow-hidden rounded-md border text-sm">
      {options.map((o) => (
        <label key={o.value} className="relative cursor-pointer">
          <input type="radio" name={name} value={o.value} checked={value === o.value}
            onChange={() => onChange(o.value)} className="peer absolute opacity-0" />
          <span className="block px-3.5 py-1.5 peer-checked:bg-primary peer-checked:text-primary-foreground
            peer-focus-visible:outline-2 peer-focus-visible:-outline-offset-2 peer-focus-visible:outline-primary">
            {o.label}
          </span>
        </label>
      ))}
    </div>
  );
}

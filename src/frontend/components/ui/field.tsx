/**
 * Field — Input / Textarea với label, helper text và error state.
 * Theo SaasAble forms.css: focus ring navy, border-radius lớn (rounded-xl = 20px).
 */
import { clsx } from "clsx";
import type { InputHTMLAttributes, TextareaHTMLAttributes } from "react";

type BaseFieldProps = {
  label?: string;
  helper?: string;
  error?: string;
  id: string;
  className?: string;
};

type InputFieldProps = BaseFieldProps &
  InputHTMLAttributes<HTMLInputElement> & {
    multiline?: false;
  };

type TextareaFieldProps = BaseFieldProps &
  TextareaHTMLAttributes<HTMLTextAreaElement> & {
    multiline: true;
  };

type FieldProps = InputFieldProps | TextareaFieldProps;

const inputBase = clsx(
  "w-full rounded-xl border border-line bg-paper px-4 py-2.5 text-sm text-ink",
  "placeholder:text-muted",
  "transition-[border-color,box-shadow] duration-[180ms]",
  "focus:outline-none focus:border-blue focus:shadow-[0_0_0_3px_color-mix(in_srgb,var(--dm-blue)_10%,transparent)]",
  "disabled:cursor-not-allowed disabled:opacity-60"
);

export function Field(props: FieldProps) {
  const { label, helper, error, id, className, multiline, ...rest } = props as FieldProps & {
    multiline?: boolean;
  };

  return (
    <div className={clsx("flex flex-col gap-1.5", className)}>
      {label && (
        <label
          htmlFor={id}
          className="text-xs font-semibold text-ink2 tracking-wide"
        >
          {label}
        </label>
      )}

      {multiline ? (
        <textarea
          id={id}
          className={clsx(inputBase, error && "border-flag focus:border-flag focus:shadow-[0_0_0_3px_color-mix(in_srgb,var(--dm-flag)_10%,transparent)]")}
          {...(rest as TextareaHTMLAttributes<HTMLTextAreaElement>)}
        />
      ) : (
        <input
          id={id}
          className={clsx(inputBase, error && "border-flag focus:border-flag focus:shadow-[0_0_0_3px_color-mix(in_srgb,var(--dm-flag)_10%,transparent)]")}
          {...(rest as InputHTMLAttributes<HTMLInputElement>)}
        />
      )}

      {error ? (
        <p className="text-xs text-flag">{error}</p>
      ) : helper ? (
        <p className="text-xs text-muted">{helper}</p>
      ) : null}
    </div>
  );
}

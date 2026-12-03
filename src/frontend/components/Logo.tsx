import Image from "next/image";

type LogoProps = {
  className?: string;
  priority?: boolean;
  alt?: string;
  width?: number;
  height?: number;
};

/**
 * DealMind Brand Logo component
 * Renders the official DealMind monogram logo mark.
 */
export default function Logo({
  className = "h-8 w-auto",
  priority = false,
  alt = "DealMind Logo",
  width = 512,
  height = 512,
}: LogoProps) {
  return (
    <Image
      src="/images/new_logo-removebg-preview.png"
      alt={alt}
      width={width}
      height={height}
      priority={priority}
      className={`object-contain ${className}`}
    />
  );
}

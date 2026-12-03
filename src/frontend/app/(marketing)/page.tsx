import Hero from "@/components/Hero";
import CapabilityMarquee from "@/components/CapabilityMarquee";
import RevenueActivation from "@/components/RevenueActivation";
import HowItWorks from "@/components/HowItWorks";
import StarFeatures from "@/components/StarFeatures";
import Roles from "@/components/Roles";
import BenefitStats from "@/components/BenefitStats";
import Testimonials from "@/components/Testimonials";
import Integrations from "@/components/Integrations";
import CTA from "@/components/CTA";

export default function Home() {
  return (
    <>
      <Hero />
      <CapabilityMarquee />
      <RevenueActivation />
      <HowItWorks />
      <StarFeatures />
      <Roles />
      <BenefitStats />
      <Testimonials />
      <Integrations />
      <CTA />
    </>
  );
}

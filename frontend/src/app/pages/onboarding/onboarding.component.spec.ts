import { TestBed } from "@angular/core/testing";
import { By } from "@angular/platform-browser";
import { NgForm } from "@angular/forms";
import { provideRouter } from "@angular/router";
import { of } from "rxjs";
import { ApiService } from "../../core/api.service";
import { AuthService } from "../../core/auth.service";
import { UiService } from "../../core/ui.service";
import { OnboardingComponent } from "./onboarding.component";

describe("OnboardingComponent", () => {
  const api = {
    get: vi.fn(() =>
      of([
        {
          id: 1,
          slug: "starter",
          name: "Starter",
          description: "",
          price: 0,
          currency: "LKR",
          duration_days: 30,
          member_limit: 100,
          coach_limit: 5,
          features: [],
          is_active: true,
          sort_order: 1,
          version: 1,
        },
      ]),
    ),
    post: vi.fn(),
  };
  const auth = {
    user: { email: "owner@example.com" },
    logout: vi.fn(),
  };
  const ui = {
    error: vi.fn(),
    success: vi.fn(),
  };

  beforeEach(async () => {
    api.get.mockClear();
    api.post.mockClear();
    await TestBed.configureTestingModule({
      imports: [OnboardingComponent],
      providers: [
        provideRouter([]),
        { provide: ApiService, useValue: api },
        { provide: AuthService, useValue: auth },
        { provide: UiService, useValue: ui },
      ],
    }).compileComponents();
  });

  it("blocks an empty or malformed application before posting", async () => {
    const fixture = TestBed.createComponent(OnboardingComponent);
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    const form = fixture.debugElement
      .query(By.directive(NgForm))
      .injector.get(NgForm);
    expect(form.invalid).toBe(true);
    form.form.controls["email"].setValue("not-an-email");
    expect(form.form.controls["email"].hasError("email")).toBe(true);

    const phone = form.form.controls["phone"];
    phone.setValue("call-123");
    expect(phone.hasError("pattern")).toBe(true);
    phone.setValue("+94 77 123 4567");
    expect(phone.valid).toBe(true);

    const website = form.form.controls["website"];
    website.setValue("http://gym.example");
    expect(website.hasError("pattern")).toBe(true);
    website.setValue("HTTPS://gym.example");
    expect(website.valid).toBe(true);

    fixture.nativeElement
      .querySelector("form")
      .dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    fixture.detectChanges();

    expect(api.post).not.toHaveBeenCalled();
  });
});

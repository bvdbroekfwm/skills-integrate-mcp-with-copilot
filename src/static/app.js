document.addEventListener("DOMContentLoaded", () => {
  const activitiesList = document.getElementById("activities-list");
  const activitySelect = document.getElementById("activity");
  const signupForm = document.getElementById("signup-form");
  const signupContainer = document.getElementById("signup-container");
  const messageDiv = document.getElementById("message");
  const accountButton = document.getElementById("account-button");
  const accountMenu = document.getElementById("account-menu");
  const loginButton = document.getElementById("login-button");
  const logoutButton = document.getElementById("logout-button");
  const loginDialog = document.getElementById("login-dialog");
  const loginForm = document.getElementById("login-form");
  const loginError = document.getElementById("login-error");
  let isTeacher = false;

  function showMessage(message, type) {
    messageDiv.textContent = message;
    messageDiv.className = type;
  }

  function updateAccount(authenticated) {
    isTeacher = authenticated;
    signupContainer.classList.toggle("hidden", !authenticated);
    loginButton.classList.toggle("hidden", authenticated);
    logoutButton.classList.toggle("hidden", !authenticated);
  }

  function closeAccountMenu() {
    accountMenu.classList.add("hidden");
    accountButton.setAttribute("aria-expanded", "false");
  }

  accountButton.addEventListener("click", () => {
    const isOpen = accountMenu.classList.toggle("hidden") === false;
    accountButton.setAttribute("aria-expanded", String(isOpen));
  });

  loginButton.addEventListener("click", () => {
    closeAccountMenu();
    loginError.classList.add("hidden");
    loginDialog.showModal();
  });
  document.getElementById("cancel-login").addEventListener("click", () => {
    loginDialog.close();
  });
  loginDialog.addEventListener("close", () => loginForm.reset());

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    loginError.classList.add("hidden");
    try {
      const response = await fetch("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: document.getElementById("username").value,
          password: document.getElementById("password").value,
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        loginError.textContent = result.detail || "Unable to log in.";
        loginError.classList.remove("hidden");
        return;
      }
      updateAccount(true);
      loginDialog.close();
      showMessage("Teacher login successful.", "success");
      await fetchActivities();
    } catch (error) {
      loginError.textContent = "Unable to log in. Please try again.";
      loginError.classList.remove("hidden");
      console.error("Error logging in:", error);
    }
  });

  logoutButton.addEventListener("click", async () => {
    try {
      const response = await fetch("/auth/logout", { method: "POST" });
      if (!response.ok) throw new Error("Logout request failed");
      updateAccount(false);
      closeAccountMenu();
      showMessage("You have logged out.", "success");
      await fetchActivities();
    } catch (error) {
      showMessage("Unable to log out. Please try again.", "error");
      console.error("Error logging out:", error);
    }
  });

  async function fetchActivities() {
    try {
      const response = await fetch("/activities");
      if (!response.ok) throw new Error("Could not load activities");
      const activities = await response.json();
      const selectedActivity = activitySelect.value;
      activitiesList.replaceChildren();
      activitySelect.replaceChildren(new Option("-- Select an activity --", ""));

      Object.entries(activities).forEach(([name, details]) => {
        const card = document.createElement("div");
        card.className = "activity-card";
        const heading = document.createElement("h4");
        heading.textContent = name;
        const description = document.createElement("p");
        description.textContent = details.description;
        const schedule = document.createElement("p");
        const scheduleLabel = document.createElement("strong");
        scheduleLabel.textContent = "Schedule: ";
        schedule.append(scheduleLabel, details.schedule);
        const availability = document.createElement("p");
        const availabilityLabel = document.createElement("strong");
        availabilityLabel.textContent = "Availability: ";
        availability.append(
          availabilityLabel,
          `${details.max_participants - details.participants.length} spots left`
        );
        card.append(heading, description, schedule, availability);

        const participants = document.createElement("div");
        participants.className = "participants-container";
        if (details.participants.length === 0) {
          const empty = document.createElement("p");
          const text = document.createElement("em");
          text.textContent = "No participants yet";
          empty.append(text);
          participants.append(empty);
        } else {
          const section = document.createElement("div");
          section.className = "participants-section";
          const title = document.createElement("h5");
          title.textContent = "Participants:";
          const list = document.createElement("ul");
          list.className = "participants-list";
          details.participants.forEach((email) => {
            const item = document.createElement("li");
            const label = document.createElement("span");
            label.className = "participant-email";
            label.textContent = email;
            item.append(label);
            if (isTeacher) {
              const remove = document.createElement("button");
              remove.className = "delete-btn";
              remove.type = "button";
              remove.textContent = "❌";
              remove.setAttribute("aria-label", `Unregister ${email} from ${name}`);
              remove.addEventListener("click", () => unregister(name, email));
              item.append(remove);
            }
            list.append(item);
          });
          section.append(title, list);
          participants.append(section);
        }
        card.append(participants);
        activitiesList.append(card);
        activitySelect.add(new Option(name, name));
      });
      activitySelect.value = selectedActivity || "";
    } catch (error) {
      activitiesList.textContent = "Failed to load activities. Please try again later.";
      console.error("Error fetching activities:", error);
    }
  }

  async function updateSignup(activity, email, action, method) {
    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(activity)}/${action}?email=${encodeURIComponent(email)}`,
        { method }
      );
      const result = await response.json();
      if (response.status === 401) {
        updateAccount(false);
        await fetchActivities();
      }
      showMessage(result.message || result.detail || "An error occurred", response.ok ? "success" : "error");
      if (response.ok) {
        signupForm.reset();
        await fetchActivities();
      }
    } catch (error) {
      showMessage("Unable to update registration. Please try again.", "error");
      console.error("Error updating registration:", error);
    }
  }

  function unregister(activity, email) {
    return updateSignup(activity, email, "unregister", "DELETE");
  }

  signupForm.addEventListener("submit", (event) => {
    event.preventDefault();
    updateSignup(activitySelect.value, document.getElementById("email").value, "signup", "POST");
  });

  async function initialize() {
    try {
      const response = await fetch("/auth/session");
      if (!response.ok) throw new Error("Could not check teacher session");
      const session = await response.json();
      updateAccount(session.authenticated);
    } catch (error) {
      updateAccount(false);
      showMessage("Unable to check teacher login status.", "error");
      console.error("Error checking teacher session:", error);
    }
    await fetchActivities();
  }

  initialize();
});

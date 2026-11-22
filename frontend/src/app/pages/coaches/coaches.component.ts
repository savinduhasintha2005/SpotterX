
import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';

// Coach data structure 
interface Coach {
  id: number;
  name: string;
  specialty: string;
  member_count: number;
  is_active: boolean;
}

@Component({
  selector: 'app-coaches',
  imports: [CommonModule, FormsModule],
  templateUrl: './coaches.component.html',
  styleUrl: './coaches.component.scss',
  
})
export class CoachesComponent {

  coaches: Coach[] = [
    {
      id: 1,
      name: 'Nimal Perera',
      specialty: 'Strength & Conditioning',
      member_count: 12,
      is_active: true
    },
    {
      id: 2,
      name: 'Kasun Silva',
      specialty: 'Weight Loss',
      member_count: 800,
      is_active: true
    },
    {
      id: 3,
      name: 'Amal Fernando',
      specialty: 'Bodybuilding',
      member_count: 0,
      is_active: false
    }
  ];

search: string = '';

get filteredCoaches(): Coach[] {

  const searchText = this.search.trim().toLowerCase();

  return this.coaches.filter((coach) => {

    return (
      coach.name.toLowerCase().includes(searchText) ||
      coach.specialty.toLowerCase().includes(searchText)
    );

  });

}


}
